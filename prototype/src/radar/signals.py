"""Ценовые и платёжные сигналы — только код, без ИИ."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DrawdownSignal:
    triggered: bool
    drop: float  # доля падения от максимума lookback, 0..1
    lookback_max: float
    last: float
    level: str  # yellow при ≥15%, red-adjacent info при ≥25% не используем как red


def silent_drawdown(prices: list[float], lookback: int = 20,
                    yellow: float = 0.15, strong: float = 0.25) -> DrawdownSignal:
    """Тихая просадка: падение чистой цены от максимума за lookback торговых дней."""
    if not prices:
        return DrawdownSignal(False, 0.0, 0.0, 0.0, "info")
    window = prices[-lookback:] if len(prices) >= lookback else prices
    peak = max(window)
    last = window[-1]
    if peak <= 0:
        return DrawdownSignal(False, 0.0, peak, last, "info")
    drop = (peak - last) / peak
    if drop >= strong or drop >= yellow:
        return DrawdownSignal(True, drop, peak, last, "yellow")
    return DrawdownSignal(False, drop, peak, last, "info")


def payment_status_level(execution: str | None) -> str | None:
    """Коды исполнения купона из API Т-Инвестиций: E исполнено, TD задержка, D дефолт."""
    if not execution:
        return None
    code = execution.strip().upper()
    if code in {"TD", "D"}:
        return "red"
    return None
