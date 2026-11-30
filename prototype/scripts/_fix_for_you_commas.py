from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "radar" / "pulse.py"
text = p.read_text(encoding="utf-8")

old = '''def build_for_you_rules(card: Card, snap: dict[str, Any]) -> str:
    """Запасной текст без модели — только по типу события и цифрам."""
    paper = snap.get("paper") or "этой бумаги"
    qty = snap.get("qty") or 0
    notional = snap.get("notional_rub") or 0
    coupon = snap.get("next_coupon_rub") or 0
    et = card.event_type or ""
    if et in {"payment_default", "payment_delay", "technical_default"}:
        return (
            f"У вас в демо-портфеле {qty} шт. {paper} "
            f"(номинал ≈ {notional:,} ₽). Ближайший купон по позиции "
            f"≈ {coupon:,} ₽ — это около {snap.get('portfolio_share_pct')}% портфеля. "
            f"Событие про выплату: откройте бумагу, проверьте дату купона и новое сообщение эмитента. "
            f"Это не совет покупать или продавать."
        ).replace(",", " ")
    if et == "offer":
        return (
            f"У вас {qty} шт. {paper}. По выпуску оферта — "
            f"смотрите дату и условия выкупа в карточке бумаги. "
            f"Решение только ваше."
        )
    return (
        f"У вас {qty} шт. {paper} (номинал ≈ {notional:,} ₽). "
        f"Событие касается этой бумаги из Избранного — "
        f"ниже факты и ссылки, чтобы быстро разобраться."
    ).replace(",", " ")
'''

new = '''def _rub(n: int | float) -> str:
    return f"{int(n):,}".replace(",", " ")


def build_for_you_rules(card: Card, snap: dict[str, Any]) -> str:
    """Запасной текст без модели — только по типу события и цифрам."""
    paper = snap.get("paper") or "этой бумаги"
    qty = snap.get("qty") or 0
    notional = snap.get("notional_rub") or 0
    coupon = snap.get("next_coupon_rub") or 0
    et = card.event_type or ""
    if et in {"payment_default", "payment_delay", "technical_default"}:
        return (
            f"У вас в демо-портфеле {qty} шт. {paper} "
            f"(номинал ≈ {_rub(notional)} ₽). Ближайший купон по позиции "
            f"≈ {_rub(coupon)} ₽ — это около {snap.get('portfolio_share_pct')}% портфеля. "
            f"Событие про выплату: откройте бумагу, проверьте дату купона и новое сообщение эмитента. "
            f"Это не совет покупать или продавать."
        )
    if et == "offer":
        return (
            f"У вас {qty} шт. {paper}. По выпуску оферта — "
            f"смотрите дату и условия выкупа в карточке бумаги. "
            f"Решение только ваше."
        )
    return (
        f"У вас {qty} шт. {paper} (номинал ≈ {_rub(notional)} ₽). "
        f"Событие касается этой бумаги из Избранного — "
        f"ниже факты и ссылки, чтобы быстро разобраться."
    )
'''

if old not in text:
    raise SystemExit("for_you_rules block not found")
p.write_text(text.replace(old, new, 1), encoding="utf-8")
print("for_you commas fixed")
