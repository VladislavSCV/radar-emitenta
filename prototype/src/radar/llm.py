"""Сменный клиент модели. ИИ только предлагает тип события и цитату."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol

EVENT_TYPES = (
    "technical_default",
    "payment_default",
    "payment_delay",
    "bankruptcy",
    "covenant_breach",
    "price_drop",
    "offer",
    "rating_action",
    "management_change",
    "terms_change",
    "major_deal",
    "none",
)

EXTRACT_PROMPT = """Ты извлекаешь одно важное событие из официального сообщения эмитента облигаций.
Верни ТОЛЬКО JSON без markdown:
{"event_type":"...","quote":"...","headline":"...","what_happened":"...","issuer_name":"...","instrument_name":"...","unknown":["..."]}

event_type — ровно одно из:
technical_default, payment_default, payment_delay, bankruptcy, covenant_breach,
price_drop, offer, rating_action, management_change, terms_change, major_deal, none.

quote — непрерывный дословный фрагмент ИСХОДНОГО текста (не перефразировать, не сокращать слова).
headline — одна короткая строка для уведомления, без новых цифр.
what_happened — простыми словами; даты и суммы только если они есть в тексте.
unknown — чего в сообщении нет.
none — если это рядовая выплата купона или событие не из списка.
"""


@dataclass
class Extraction:
    event_type: str | None = None
    quote: str = ""
    headline: str = ""
    what_happened: str = ""
    issuer_name: str = ""
    instrument_name: str = ""
    unknown: list[str] = field(default_factory=list)
    error: str = ""


class LLMClient(Protocol):
    def extract(self, text: str) -> Extraction: ...
    def complete(self, system: str, user: str) -> str: ...


_RULES = [
    ("technical_default", r"техническ\w* дефолт"),
    ("payment_default", r"не исполнил|не выплатил|не произв[её]л\w*|не произвед\w+|неисполнени"),
    ("payment_delay", r"задержк|задержив|перенос\w* выплат"),
    ("bankruptcy", r"банкротств|о намерении обратиться в арбитражн|заявлен\w+ иск"),
    ("covenant_breach", r"нарушен\w+ ковенант|ковенант\w+ наруш"),
    ("price_drop", r"снижени\w+ цен|просадк\w+ цен|цена облигаци\w+ сниз"),
    ("offer", r"оферт"),
    ("rating_action", r"рейтинг"),
    ("management_change", r"смен\w+ (генерального|руководител)|назначен\w+ нов"),
    ("terms_change", r"изменени\w+ условий|изменени\w+ параметров"),
    ("major_deal", r"существенн\w+ сделк|крупн\w+ сделк"),
    ("none", r"исполнил обязательство по выплате|выплат\w+ купон\w+ доход\w+ в полном"),
]
_TITLES = {
    "technical_default": "Признаки технического дефолта",
    "payment_default": "Выплата не исполнена",
    "payment_delay": "Задержка выплаты",
    "bankruptcy": "Банкротство или иск",
    "covenant_breach": "Нарушение ковенантов",
    "price_drop": "Просадка цены облигации",
    "offer": "Оферта по облигации",
    "rating_action": "Рейтинговое действие",
    "management_change": "Смена руководства",
    "terms_change": "Изменение условий выпуска",
    "major_deal": "Существенная сделка эмитента",
    "none": "Важного события нет",
}


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[А-ЯA-Z«])|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def _find(text: str, label: str) -> str:
    m = re.search(rf"^{label}:\s*(.+)$", text, re.M)
    return m.group(1).strip() if m else ""


def _parse_json_blob(content: str) -> dict:
    content = (content or "").strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content)
        content = re.sub(r"\s*```$", "", content)
    try:
        obj = json.loads(content)
        return obj if isinstance(obj, dict) else {}
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", content, re.S)
        if not m:
            return {}
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else {}
        except json.JSONDecodeError:
            return {}


def _parse_extraction(obj: dict) -> Extraction:
    et = obj.get("event_type")
    if et not in EVENT_TYPES:
        et = None
    unk = obj.get("unknown") or []
    if isinstance(unk, str):
        unk = [unk]
    return Extraction(
        event_type=et,
        quote=str(obj.get("quote") or ""),
        headline=str(obj.get("headline") or ""),
        what_happened=str(obj.get("what_happened") or ""),
        issuer_name=str(obj.get("issuer_name") or ""),
        instrument_name=str(obj.get("instrument_name") or ""),
        unknown=[str(x) for x in unk],
    )


class KeywordClient:
    """Детерминированный клиент: правила по ключевым словам. Для тестов и запасной путь."""

    def complete(self, system: str, user: str) -> str:
        return ""

    def extract(self, text: str) -> Extraction:
        sents = _sentences(text)
        for etype, pat in _RULES:
            for s in sents:
                if re.search(pat, s, re.I):
                    if etype == "none":
                        return Extraction(event_type="none", error="важного события нет")
                    return Extraction(
                        event_type=etype, quote=s,
                        headline=_TITLES[etype],
                        what_happened=f"Эмитент сообщил: {s}",
                        issuer_name=_find(text, "Эмитент") or _find(text, "ЭМИТЕНТ"),
                        instrument_name=_find(text, "Облигации"),
                        unknown=["Причины и дальнейшие действия эмитента, если не указаны в сообщении"],
                    )
        return Extraction(error="событие не найдено")


class RealLLMClient:
    """OpenAI-совместимый / YandexGPT chat completions. Ключ не выводится."""

    def __init__(self, env: dict | None = None):
        src = env if env is not None else os.environ
        self._provider = (src.get("LLM_PROVIDER") or "openai").strip().lower()
        self._key = (src.get("YANDEX_API_KEY") or src.get("LLM_API_KEY") or "").strip()
        # при дублях в .env load_env уже оставляет последнее значение
        self._folder = (src.get("YANDEX_FOLDER_ID") or "").strip()
        default_base = (
            "https://ai.api.cloud.yandex.net/v1"
            if self._provider == "yandex"
            else "https://api.openai.com/v1"
        )
        self._base = (src.get("LLM_BASE_URL") or default_base).rstrip("/")
        model = (src.get("LLM_MODEL") or "").strip()
        if self._provider == "yandex":
            if not model:
                model = "yandexgpt-lite"
            if self._folder and not model.startswith("gpt://"):
                model = f"gpt://{self._folder}/{model}"
                if not model.endswith("/latest") and model.count("/") == 3:
                    model = model + "/latest"
        self._model = model or "gpt-4o-mini"

    def _chat(self, system: str, user: str, *, json_mode: bool = False,
              max_tokens: int = 800) -> str:
        if not self._key:
            return ""
        if self._provider == "yandex" and not self._folder and not self._model.startswith("gpt://"):
            return ""
        body_obj: dict = {
            "model": self._model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user[:12000]},
            ],
        }
        if self._provider != "yandex":
            if json_mode:
                body_obj["response_format"] = {"type": "json_object"}
        else:
            body_obj["max_tokens"] = max_tokens
        payload = json.dumps(body_obj).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": (
                "Api-Key " + self._key if self._provider == "yandex"
                else "Bearer " + self._key
            ),
        }
        if self._provider == "yandex" and self._folder:
            headers["x-folder-id"] = self._folder
        req = urllib.request.Request(
            self._base + "/chat/completions",
            data=payload,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            return str(body["choices"][0]["message"]["content"] or "")
        except Exception:
            return ""

    def complete(self, system: str, user: str) -> str:
        return self._chat(system, user, json_mode=False, max_tokens=400).strip()

    def extract(self, text: str) -> Extraction:
        content = self._chat(EXTRACT_PROMPT, text, json_mode=True, max_tokens=800)
        if not content:
            if not self._key:
                return Extraction(error="ключ не задан")
            if self._provider == "yandex" and not self._folder and not self._model.startswith("gpt://"):
                return Extraction(error="нет YANDEX_FOLDER_ID")
            return Extraction(error="вызов модели не удался")
        obj = _parse_json_blob(content)
        ext = _parse_extraction(obj)
        if not ext.event_type:
            return Extraction(error="модель не вернула тип события")
        if ext.event_type == "none":
            return Extraction(event_type="none", error="важного события нет")
        return ext


class FallbackClient:
    """Сначала модель; если тип не извлечён — правила по ключевым словам (для сырых API-текстов)."""

    def __init__(self, primary: LLMClient, fallback: LLMClient | None = None):
        self._primary = primary
        self._fallback = fallback or KeywordClient()

    def complete(self, system: str, user: str) -> str:
        text = self._primary.complete(system, user)
        if text:
            return text
        return self._fallback.complete(system, user)

    def extract(self, text: str) -> Extraction:
        ext = self._primary.extract(text)
        if ext.event_type and ext.event_type != "none":
            return ext
        if ext.event_type == "none":
            return ext
        fb = self._fallback.extract(text)
        if fb.event_type and fb.event_type != "none":
            if fb.unknown is None:
                fb.unknown = []
            fb.unknown = list(fb.unknown) + [
                f"модель не справилась ({ext.error or 'нет типа'}), сработали правила"
            ]
            return fb
        return ext


def choose_client(env: dict | None = None, prefer: str = "auto") -> LLMClient:
    """auto: ключ есть → RealLLMClient + keyword fallback, иначе KeywordClient."""
    src = env if env is not None else dict(os.environ)
    if prefer == "keyword":
        return KeywordClient()
    if prefer == "llm":
        return FallbackClient(RealLLMClient(env=src))
    if src.get("YANDEX_API_KEY") or src.get("LLM_API_KEY"):
        return FallbackClient(RealLLMClient(env=src))
    return KeywordClient()
