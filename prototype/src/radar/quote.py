"""Проверка цитаты: дословно в тексте, разница только в пробелах/переносах."""
import re
from dataclasses import dataclass

_WS = re.compile(r"\s+")


@dataclass(frozen=True)
class QuoteResult:
    ok: bool
    start: int | None = None  # позиции в ИСХОДНОМ тексте, end не включительно
    end: int | None = None
    reason: str = ""


def _normalize(text: str) -> tuple[str, list[int]]:
    """Схлопывает пробельные серии в один пробел; возвращает карту индексов."""
    out: list[str] = []
    idx: list[int] = []
    for m in re.finditer(r"\S+|\s+", text):
        if m.group().isspace():
            out.append(" ")
            idx.append(m.start())
        else:
            for i, ch in enumerate(m.group()):
                out.append(ch)
                idx.append(m.start() + i)
    return "".join(out), idx


def verify_quote(quote: str, source_text: str) -> QuoteResult:
    q = _WS.sub(" ", (quote or "")).strip()
    if not q:
        return QuoteResult(False, reason="пустая цитата")
    norm, idx = _normalize(source_text or "")
    pos = norm.find(q)
    if pos < 0:
        return QuoteResult(False, reason="цитаты нет в тексте источника")
    start = idx[pos]
    end = idx[pos + len(q) - 1] + 1
    return QuoteResult(True, start, end)
