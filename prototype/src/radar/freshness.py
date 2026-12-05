"""Свежесть алертов: живые сигналы да, архив и дальний график — нет."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

MOSCOW = timezone(timedelta(hours=3))


def moscow_today(now: datetime | None = None) -> date:
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(MOSCOW).date()


def previous_trading_day(day: date) -> date:
    cursor = day - timedelta(days=1)
    while cursor.weekday() >= 5:
        cursor -= timedelta(days=1)
    return cursor


def parse_day(raw: str | None) -> date | None:
    text = (raw or "").strip()
    if len(text) < 10:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def share_day_fresh(candle_day: date | None, today: date | None = None) -> bool:
    """Цена: свеча сегодняшней сессии или только что закрывшейся предыдущей.

    Падение/рост из избранного — нормальный сигнал (CNRU −3% и т.п.).
    Повтор того же fingerprint в Telegram не шлём (журнал отдельно).
    """
    if candle_day is None:
        return False
    today = today or moscow_today()
    return candle_day == today or candle_day == previous_trading_day(today)


def disclosure_fresh(published_at: str | None, today: date | None = None) -> bool:
    """Раскрытие эмитента: дата публикации — сегодня по Москве."""
    day = parse_day(published_at)
    if day is None:
        return False
    today = today or moscow_today()
    return day == today


def _in_last_days(day: date | None, today: date, days: int = 7) -> bool:
    if day is None:
        return False
    return today - timedelta(days=days) <= day <= today


def bond_event_fresh(
    *,
    pay_date: str | None = None,
    real_pay_date: str | None = None,
    default_date: str | None = None,
    today: date | None = None,
    unseen: bool = False,
) -> bool:
    """Облигация/эмитент: свежий факт, не календарь выплат на годы вперёд.

    Проходит недавняя (до 7 дней) default_date / real_pay_date или pay_date.
    Будущий купон без свежего default/real — не новость.
    Старый архив только из‑за «нового» fingerprint не поднимаем.
    """
    today = today or moscow_today()
    pay = parse_day(pay_date)
    real = parse_day(real_pay_date)
    default = parse_day(default_date)
    recent_actual = _in_last_days(real, today) or _in_last_days(default, today)
    if recent_actual:
        return True
    future_schedule = pay is not None and pay > today
    if future_schedule:
        return False
    if _in_last_days(pay, today):
        return True
    # unseen без свежей даты = архив, не алерт
    del unseen
    return False
