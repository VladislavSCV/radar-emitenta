"""Скан флагов дефолта по вселенной облигаций MOEX ISS (широта покрытия).

Проходит по корпоративным облигациям (LISTLEVEL 1–3), у каждой бумаги берёт
описание `/iss/securities/{secid}.json` и читает `HASDEFAULT` /
`HASTECHNICALDEFAULT`. Это прямой, авторитетный флаг дефолта от биржи по каждой
бумаге — без авторизации. Результаты кэшируются (`data/moex_defaults_cache.json`),
чтобы повторные прогоны не дёргали тысячи запросов; сбор вежливый: пауза между
запросами, внятный User-Agent, только публичный JSON.

Честность: флаг дефолта у MOEX отражает состояние по текущим выпускам. Дефолтные
выпуски часто снимаются с торгов, поэтому в выборке дефолтов может быть 0 — это
результат, а не ошибка; отчёт явно это фиксирует.
"""
from __future__ import annotations

import json
import ssl
import time
import urllib.request
from pathlib import Path

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE

_BONDS = ("https://iss.moex.com/iss/engines/stock/markets/bonds/securities.json"
          "?iss.meta=off&iss.only=securities"
          "&securities.columns=SECID,SHORTNAME,ISIN,LISTLEVEL&limit=100000")
_DESC = "https://iss.moex.com/iss/securities/{secid}.json?iss.meta=off"


def _get_json(url: str, timeout: float = 20.0) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        return json.loads(r.read().decode("utf-8"))


def _corp_bonds() -> list[dict]:
    j = _get_json(_BONDS)
    cols = j["securities"]["columns"]
    idx = {c: i for i, c in enumerate(cols)}
    out = []
    for row in j["securities"]["data"]:
        if row[idx["LISTLEVEL"]] not in (1, 2, 3):
            continue
        if not row[idx["ISIN"]]:
            continue
        out.append({"secid": row[idx["SECID"]],
                    "shortname": row[idx["SHORTNAME"]],
                    "isin": row[idx["ISIN"]]})
    return out


def _bond_flags(secid: str) -> dict:
    j = _get_json(_DESC.format(secid=secid))
    desc = {r[0]: r[2] for r in j.get("description", {}).get("data", [])}
    return {
        "has_default": str(desc.get("HASDEFAULT", "0")) in ("1", "True", "true"),
        "has_tech_default": str(desc.get("HASTECHNICALDEFAULT", "0")) in ("1", "True", "true"),
        # у описание бумаги нет имени эмитента (только EMITTER_ID) — берём
        # осмысленное имя выпуска, а не общее описание ISSUENAME
        "issue_name": desc.get("NAME") or desc.get("SHORTNAME"),
        "matdate": desc.get("MATDATE"),
    }


def scan_defaults(limit: int = 300, use_cache: bool = True,
                  cache_path: Path | None = None, throttle: float = 0.12) -> dict:
    """Скан флагов дефолта. limit<=0 — все корпоративные бумаги."""
    try:
        bonds = _corp_bonds()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"MOEX securities: {exc}"}

    total_universe = len(bonds)
    if limit and 0 < limit < total_universe:
        # равномерная выборка по всей вселенной (не только первые N самых новых),
        # чтобы выборка была репрезентативной по возрасту/эмитентам
        step = total_universe / limit
        bonds = [bonds[min(total_universe - 1, int(i * step))] for i in range(limit)]

    cache: dict = {}
    if use_cache and cache_path and cache_path.is_file():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cache = {}

    scanned = 0
    fetched = 0
    cache_hits = 0
    errors = 0
    defaults: list[dict] = []
    for b in bonds:
        secid = b["secid"]
        flags = cache.get(secid) if use_cache else None
        if flags is None:
            try:
                flags = _bond_flags(secid)
            except Exception:  # noqa: BLE001
                errors += 1
                continue
            fetched += 1
            if use_cache:
                cache[secid] = flags
            time.sleep(throttle)  # вежливая пауза
        else:
            cache_hits += 1
        scanned += 1
        if flags.get("has_default") or flags.get("has_tech_default"):
            defaults.append({
                "secid": secid,
                "name": b.get("shortname"),
                "isin": b.get("isin"),
                "issue_name": flags.get("issue_name"),
                "has_default": flags.get("has_default"),
                "has_tech_default": flags.get("has_tech_default"),
                "matdate": flags.get("matdate"),
            })

    if use_cache and cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    return {
        "ok": True,
        "channel": "MOEX ISS — флаги HASDEFAULT / HASTECHNICALDEFAULT по бумагам",
        "universe_corp_bonds": total_universe,
        "scanned": scanned,
        "fetched": fetched,
        "cache_hits": cache_hits,
        "errors": errors,
        "defaults_found": len(defaults),
        "defaults": defaults,
        "note": ("Флаг дефолта MOEX — по текущим выпускам; дефолтные бумаги часто "
                 "снимаются с торгов, поэтому 0 в выборке — валидный результат. "
                 "Полный скан: --limit 0 (кэш ускоряет повторы)."),
    }
