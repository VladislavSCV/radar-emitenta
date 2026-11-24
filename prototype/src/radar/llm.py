"""Сменный клиент модели. ИИ только предлагает тип события и цитату."""
import os
import re
from dataclasses import dataclass, field
from typing import Protocol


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


# (тип события, ключевые слова); порядок = приоритет
_RULES = [
    ("technical_default", r"технически\w* дефолт"),
    ("payment_default", r"не исполнил|не выплатил|не произвед\w+ выплат|неисполнени"),
    ("payment_delay", r"задержк\w+ выплат|выплат\w+ задерж|перенос\w* выплат"),
    ("price_drop", r"снижени\w+ цен|просадк\w+ цен|цена облигаци\w+ сниз"),
    ("offer", r"оферт"),
    ("rating_action", r"рейтинг"),
    ("management_change", r"смен\w+ (генерального|руководител)|назначен\w+ нов"),
    ("terms_change", r"изменени\w+ условий|изменени\w+ параметров"),
    ("major_deal", r"существенн\w+ сделк|крупн\w+ сделк"),
]
_TITLES = {
    "technical_default": "Признаки технического дефолта",
    "payment_default": "Выплата не исполнена",
    "payment_delay": "Задержка выплаты",
    "price_drop": "Просадка цены облигации",
    "offer": "Оферта по облигации",
    "rating_action": "Рейтинговое действие",
    "management_change": "Смена руководства",
    "terms_change": "Изменение условий выпуска",
    "major_deal": "Существенная сделка эмитента",
}


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[А-ЯA-Z«])|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def _find(text: str, label: str) -> str:
    m = re.search(rf"^{label}:\s*(.+)$", text, re.M)
    return m.group(1).strip() if m else ""


class KeywordClient:
    """Детерминированный тестовый клиент: правила по ключевым словам."""

    def extract(self, text: str) -> Extraction:
        sents = _sentences(text)
        for etype, pat in _RULES:
            for s in sents:
                if re.search(pat, s, re.I):
                    return Extraction(
                        event_type=etype, quote=s,
                        headline=_TITLES[etype],
                        what_happened=f"Эмитент сообщил: {s}",
                        issuer_name=_find(text, "Эмитент"),
                        instrument_name=_find(text, "Облигации"),
                        unknown=["Причины и дальнейшие действия эмитента, если не указаны в сообщении"],
                    )
        return Extraction(error="событие не найдено")


class RealLLMClient:
    """Реальный клиент. Ключ только из LLM_API_KEY; значение нигде не выводится."""

    def __init__(self, env: dict | None = None):
        self._key = (env if env is not None else os.environ).get("LLM_API_KEY")

    def extract(self, text: str) -> Extraction:
        if not self._key:
            return Extraction(error="ключ не задан")
        # Прототип: сетевой вызов не реализован (нужен выбор провайдера).
        return Extraction(error="вызов модели не реализован в прототипе")
