"""Уровень и срок: правила, не ИИ."""
import re
from .fabrication import find_dates

RED_TYPES = {
    "payment_default", "payment_delay", "technical_default",
    "bankruptcy", "covenant_breach",
}
YELLOW_TYPES = {"price_drop", "rating_action", "put_right"}

# E2: явная таксономия. Одно событие → один тип (один уровень), не наложение.
# Семейство объединяет пересекающиеся типы; внутри семейства при дедупе
# оставляем событие с наибольшим приоритетом (см. event_family/event_priority).
EVENT_FAMILY = {
    "bankruptcy": "default",
    "payment_default": "default",
    "payment_delay": "default",
    "technical_default": "default",
    "covenant_breach": "default",
    "rating_action": "rating",
    "rating": "rating",
    "price_drop": "price",
    "put_right": "offer",
    "offer": "offer",
}
EVENT_PRIORITY = {
    "bankruptcy": 100,
    "payment_default": 90,
    "payment_delay": 80,
    "technical_default": 70,
    "covenant_breach": 60,
    "rating_action": 40,
    "rating": 40,
    "price_drop": 30,
    "put_right": 20,
    "offer": 20,
}


def classify_level(event_type: str | None) -> str:
    if event_type in RED_TYPES:
        return "red"
    if event_type in YELLOW_TYPES:
        return "yellow"
    return "info"


def event_family(event_type: str | None) -> str:
    """Семейство события для дедупа: одна карточка на (бумага, семейство)."""
    et = event_type or ""
    return EVENT_FAMILY.get(et, et or "event")


def event_priority(event_type: str | None) -> int:
    """Приоритет типа внутри семейства: выше = важнее (одно событие = один высший тип)."""
    return EVENT_PRIORITY.get(event_type or "", 0)


def extract_deadline(text: str) -> str | None:
    """Дата оферты / окна подачи: первая дата в предложении с этими словами."""
    for part in re.split(r"(?<=[.!?])\s+(?=[А-ЯA-Z«])|\n", text):
        if re.search(r"оферт|подач|приём заявок|прием заявок", part, re.I):
            dates = find_dates(part)
            if dates and not dates[0][1].startswith("invalid"):
                return dates[0][1]
    return None
