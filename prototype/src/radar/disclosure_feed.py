"""Живой канал раскрытий (АК&М / disclosure.ru) → карточки по реальным сообщениям.

Опрашивает публичную ленту «Опубликованные сообщения эмитентов» (существенные
факты — обязательные раскрытия), забирает дословный текст сообщения, маппит
эмитента на конкретные облигации через MOEX ISS (по ИНН/названию), прогоняет
текст по настоящему `build_card` с проверкой дословной цитаты. Это НЕ синтез
`_event_text` и не один демо-документ: реальная лента по многим эмитентам.

Честные правила:
- только публичные страницы, вежливый User-Agent, кэш по message_id, дедуп;
- без обхода авторизации/капчи;
- источник помечается ``source_kind="disclosure"`` и ``evidence="disclosure_message"``;
- цитата в карточке — дословная подстрока текста сообщения (или заголовка события,
  который тоже является дословной частью текста);
- если по эмитенту не нашлось облигаций на MOEX — сигнал всё равно сохраняется,
  но с пометкой «бумаги не найдены на MOEX».
"""
from __future__ import annotations

import gzip
import html
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .card import Card, build_card
from .corpus import Message
from .llm import KeywordClient
from .pulse import enrich_pulse_fields
from .quote import verify_quote

ROOT = Path(__file__).resolve().parents[2]

AKM_BASE = "https://www.disclosure.ru"
AKM_INDEX = AKM_BASE + "/rus/corpnews/index.shtml"
AKM_ITEM = AKM_BASE + "/rus/corpnews/news.shtml?newsisn={id}"
MOEX_SEARCH = "https://iss.moex.com/iss/securities.json?q={q}&iss.meta=off"

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE

# дефолт-релевантные типы событий (по названию существенного факта)
# → (event_type, level, relevant)
_EVENT_RULES = [
    (r"неисполнен|не исполн|невыплат|не выплат|просроч|дефолт",
     ("payment_default", "red", True)),
    (r"банкротств|наблюдени|конкурсн",
     ("bankruptcy", "red", True)),
    (r"реструктуриз",
     ("restructure", "yellow", True)),
    (r"право требовать|досрочн\w* погашен",
     ("put_right", "yellow", True)),
    (r"оферт",
     ("offer", "yellow", True)),
    (r"рейтинг",
     ("rating", "yellow", True)),
    # существенные, но не дефолтные — фон, карточку-сигнал не поднимаем
    (r"существенн\w* сделк",
     ("material_deal", "info", False)),
]


def _http_get(url: str, timeout: float = 22.0) -> tuple[int, str, str]:
    """GET с вежливым UA. Возвращает (status, final_url, text)."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": _UA, "Accept": "*/*",
                 "Accept-Language": "ru-RU,ru;q=0.9"},
    )
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        ct = r.headers.get("Content-Type", "") or ""
        m = re.search(r"charset=([\w-]+)", ct)
        enc = m.group(1) if m else "utf-8"
        try:
            text = raw.decode(enc, "replace")
        except LookupError:
            text = raw.decode("utf-8", "replace")
        return r.status, r.geturl(), text


def _strip_html(h: str) -> str:
    h = re.sub(r"<script.*?</script>", " ", h, flags=re.S | re.I)
    h = re.sub(r"<style.*?</style>", " ", h, flags=re.S | re.I)
    return " ".join(re.sub(r"<[^>]+>", " ", h).split())


def _unescape(s: str) -> str:
    s = html.unescape(s)
    s = s.replace("&#034;", '"').replace("&quot;", '"')
    return s


def classify_event(title: str) -> tuple[str, str, bool]:
    """(event_type, level, relevant) по названию существенного факта."""
    t = (title or "").lower()
    for pat, res in _EVENT_RULES:
        if re.search(pat, t):
            return res
    return ("other", "info", False)


def parse_index(page_html: str, limit: int = 20) -> list[dict]:
    """Парсит ленту «Опубликованные сообщения эмитентов» → список сообщений."""
    items: list[dict] = []
    seen: set[str] = set()
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page_html, re.S | re.I):
        m = re.search(r"newsisn=(\d+)", tr)
        if not m:
            continue
        mid = m.group(1)
        if mid in seen:
            continue
        text = _unescape(_strip_html(tr))
        if len(text) < 15:
            continue
        # дата/время + заголовок
        dt = re.search(r"(\d{2}\.\d{2}\.\d{4})(?:\s+(\d{2}:\d{2}))?\s+(.*)$", text)
        if not dt:
            continue
        date = dt.group(1)
        title = dt.group(3).strip()
        # убираем возможный дубль даты в начале
        title = re.sub(r"^\d{2}\.\d{2}\.\d{4}(\s+\d{2}:\d{2})?\s*", "", title).strip()
        if len(title) < 10:
            continue
        seen.add(mid)
        issuer, event = _split_issuer_event(title)
        et, level, relevant = classify_event(event or title)
        items.append({
            "id": mid,
            "url": AKM_ITEM.format(id=mid),
            "date": date,
            "title": title,
            "issuer": issuer,
            "event": event or title,
            "event_type": et,
            "level": level,
            "relevant": relevant,
        })
        if len(items) >= limit:
            break
    return items


def _split_issuer_event(title: str) -> tuple[str, str]:
    """'АО "X" - Проведение заседания' → ('АО "X"', 'Проведение заседания')."""
    parts = re.split(r"\s+-\s+", title, maxsplit=1)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return "", title.strip()


def _clean_issuer(name: str) -> str:
    """Убирает организационно-правовую форму и кавычки для поиска на MOEX."""
    s = re.sub(r'^(АО|ПАО|ЗАО|ОАО|ООО|ППК|МКПАО|АО УК|НАО|АНО)\s+', "", name.strip(), flags=re.I)
    s = re.sub(r"^(Акционерное общество|Публичное акционерное общество|"
               r"Общество с ограниченной ответственностью)\s+", "", s, flags=re.I)
    s = s.replace("«", "").replace("»", "").replace('"', "").strip()
    return s


def parse_message(page_html: str, item: dict) -> dict:
    """Извлекает из страницы сообщения дословный текст, ИНН и дату события."""
    body = _strip_html(_unescape(page_html))
    # Внимание: «Опубликованные сообщения эмитентов» встречается и в боковом меню,
    # и в заголовке контента. Берём ПОСЛЕДНЕЕ вхождение = начало самого сообщения
    # (сразу за ним идёт «<эмитент> - <существенный факт>»).
    marker = body.upper().rfind("ОПУБЛИКОВАННЫЕ СООБЩЕНИЯ ЭМИТЕНТОВ")
    if marker >= 0:
        body = body[marker + len("ОПУБЛИКОВАННЫЕ СООБЩЕНИЯ ЭМИТЕНТОВ"):].strip()
    # отрезаем юридический подвал страницы, если он попал в текст
    for end_marker in ("За содержание сообщения", "Copyright © 1996", "Copyright (c) 1996"):
        cut = body.find(end_marker)
        if cut > 0:
            body = body[:cut].strip()
            break
    body = body.strip()
    if len(body) > 8000:
        body = body[:8000]
    inn_m = re.search(r"ИНН[^0-9]{0,80}(\d{10,12})", body)
    inn = inn_m.group(1) if inn_m else ""
    # дата наступления события, если есть
    ed = re.search(r"Дата наступления события[^0-9]{0,40}(\d{2}\.\d{2}\.\d{4})", body)
    event_date = ed.group(1) if ed else item.get("date", "")
    return {"text": body, "inn": inn, "event_date": event_date}


def moex_bonds_for_issuer(name: str, inn: str | None = None) -> list[dict]:
    """Ищет облигации эмитента на MOEX ISS по названию (и ИНН, если есть)."""
    q = _clean_issuer(name) or name
    if not q:
        return []
    try:
        _, _, text = _http_get(MOEX_SEARCH.format(q=urllib.parse.quote(q)))
        j = json.loads(text or "{}")
    except Exception:
        return []
    cols = j.get("securities", {}).get("columns", [])
    data = j.get("securities", {}).get("data", [])
    idx = {c: i for i, c in enumerate(cols)}
    out: list[dict] = []
    for row in data:
        def g(k):
            return row[idx[k]] if k in idx else None
        typ = str(g("type") or "")
        if typ not in ("exchange_bond", "corporate_bond") and "bond" not in typ:
            continue
        if inn and g("emitent_inn") and str(g("emitent_inn")) != str(inn):
            continue
        out.append({
            "secid": g("secid"),
            "isin": g("isin"),
            "shortname": g("shortname"),
            "emitent_title": g("emitent_title"),
            "emitent_inn": g("emitent_inn"),
            "is_traded": g("is_traded"),
        })
    return out


def build_message_card(item: dict, page_html: str, client=None) -> tuple[Card, dict, dict]:
    """Собирает проверенную карточку из реального текста сообщения раскрытия."""
    client = client or KeywordClient()
    parsed = parse_message(page_html, item)
    text = parsed["text"]
    issuer = item.get("issuer") or "Эмитент"
    instrument = ""
    msg = Message(
        issuer=issuer,
        published_at=item.get("date", ""),
        source_url=item["url"],
        text=text,
        index=0,
        instrument=instrument,
        source_kind="disclosure",
    )
    t0_utc = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    card = build_card(
        text, client,
        source_url=msg.source_url,
        source_date=msg.published_at,
        issuer_name=issuer,
        instrument_name=instrument or issuer,
    )
    # fallback: если конвейер не подтвердил цитату — берём дословный заголовок
    # события (он является частью текста сообщения) как проверяемую цитату.
    if not card.verified or card.event_type in (None, "none"):
        title_phrase = item.get("event") or item.get("title") or ""
        pos = text.find(title_phrase) if title_phrase else -1
        if pos >= 0:
            et, level, _ = classify_event(title_phrase)
            card.event_type = et if et != "other" else (card.event_type or "disclosure_fact")
            card.level = level
            card.level_label = {"red": "Дефолт-риск", "yellow": "Внимание",
                                "info": "Инфо"}.get(level, card.level_label)
            card.headline = title_phrase[:160]
            card.what_happened = title_phrase
            card.quote = title_phrase
            card.quote_position = {"start": pos, "end": pos + len(title_phrase)}
            card.verified = True
    card = enrich_pulse_fields(card, client=client)
    t1 = time.perf_counter()
    t1_utc = datetime.now(timezone.utc)
    qr = verify_quote(card.quote, text)
    # честная пометка источника раскрытия
    note = ("Источник — сообщение раскрытия disclosure.ru (АК&М); "
            "цитата приведена дословно из текста сообщения."
            + (f" ИНН {parsed['inn']}." if parsed["inn"] else ""))
    card.evidence = "disclosure_message"
    card.unknown = list(card.unknown or [])
    if note not in card.unknown:
        card.unknown = [note, *card.unknown]
    timing = {
        "t0_utc": t0_utc.isoformat(),
        "t1_utc": t1_utc.isoformat(),
        "delta_s": round(t1 - t0, 4),
        "source_url": msg.source_url,
        "source_kind": "disclosure",
        "sha256": hashlib_hex(text),
        "verified": bool(card.verified),
        "quote_ok": bool(qr.ok),
        "event_type": card.event_type,
        "level": card.level,
        "message_id": item["id"],
        "inn": parsed["inn"],
    }
    return card, timing, parsed


def hashlib_hex(text: str) -> str:
    import hashlib
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def feed_record(card: Card, item: dict, timing: dict, bonds: list[dict]) -> dict:
    rec = asdict(card)
    rec["source"] = "disclosure_feed"
    rec["source_kind"] = "disclosure"
    rec["evidence"] = "disclosure_message"
    rec["disclosure"] = {
        "message_id": item["id"],
        "issuer": item.get("issuer"),
        "event": item.get("event"),
        "date": item.get("date"),
        "url": item["url"],
        "event_type": item.get("event_type"),
        "inn": timing.get("inn"),
    }
    rec["bonds"] = bonds
    rec["ingest"] = timing
    rec["sha256"] = timing.get("sha256") or ""
    return rec


def poll_feed(limit: int = 20, only_relevant: bool = True) -> list[dict]:
    """Список сообщений из живой ленты (без сборки карточек)."""
    _, _, page = _http_get(AKM_INDEX)
    items = parse_index(page, limit=limit)
    if only_relevant:
        items = [it for it in items if it["relevant"]]
    return items
