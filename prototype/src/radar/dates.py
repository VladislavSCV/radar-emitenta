"""Форматирование дат событий: до минуты, если в ISO есть время."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

_MSK = timezone(timedelta(hours=3))
_ISO = re.compile(
    r"(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})"
    r"(?:[T\s](?P<h>\d{2}):(?P<min>\d{2})(?::(?P<s>\d{2}))?(?P<frac>\.\d+)?)?"
    r"(?P<tz>Z|[+-]\d{2}:?\d{2})?"
)


def pick_event_datetime(*candidates: str) -> str:
    """Полная ISO-строка из API; не режем до даты."""
    for raw in candidates:
        s = (raw or "").strip()
        if s and _ISO.search(s):
            return s
    for raw in candidates:
        s = (raw or "").strip()
        if s:
            return s
    return ""


def format_ru_datetime(raw: str) -> str:
    """
    DD.MM.YYYY HH:MM — если в строке есть время (в т.ч. 00:00).
    DD.MM.YYYY — если только дата.
    Иначе исходная строка.
    """
    s = (raw or "").strip()
    if not s:
        return ""
    m = _ISO.search(s)
    if not m:
        return s
    y, mo, d = int(m["y"]), int(m["m"]), int(m["d"])
    if m["h"] is None:
        return f"{d:02d}.{mo:02d}.{y}"
    h, mi = int(m["h"]), int(m["min"])
    tz = m["tz"]
    # если есть явная TZ — показываем в МСК
    if tz:
        try:
            iso = s.replace(" ", "T", 1)
            if iso.endswith("Z"):
                iso = iso[:-1] + "+00:00"
            dt = datetime.fromisoformat(iso)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            local = dt.astimezone(_MSK)
            return f"{local.day:02d}.{local.month:02d}.{local.year} {local.hour:02d}:{local.minute:02d}"
        except ValueError:
            pass
    return f"{d:02d}.{mo:02d}.{y} {h:02d}:{mi:02d}"
