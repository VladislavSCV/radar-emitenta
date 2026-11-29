"""Уровень и срок: правила, не ИИ."""
import re
from .fabrication import find_dates

RED_TYPES = {
    "payment_default", "payment_delay", "technical_default",
    "bankruptcy", "covenant_breach",
}
YELLOW_TYPES = {"price_drop", "rating_action"}


def classify_level(event_type: str | None) -> str:
    if event_type in RED_TYPES:
        return "red"
    if event_type in YELLOW_TYPES:
        return "yellow"
    return "info"


def extract_deadline(text: str) -> str | None:
    """Дата оферты / окна подачи: первая дата в предложении с этими словами."""
    for part in re.split(r"(?<=[.!?])\s+(?=[А-ЯA-Z«])|\n", text):
        if re.search(r"оферт|подач|приём заявок|прием заявок", part, re.I):
            dates = find_dates(part)
            if dates and not dates[0][1].startswith("invalid"):
                return dates[0][1]
    return None
