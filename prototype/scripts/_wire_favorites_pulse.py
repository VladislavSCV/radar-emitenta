from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "radar" / "pulse.py"
text = p.read_text(encoding="utf-8")

old = '''def holder_snapshot(card: Card) -> dict[str, Any]:
    """Цифры по позиции: сначала боевой кэш `data/my_portfolio.json`, иначе демо."""
    from .portfolio import lookup_holding

    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    paper = card.instrument_name or card.issuer_name or ticker
    real, total_real = lookup_holding(ticker, card.issuer_name, card.instrument_name)
    if real and real.qty > 0:
'''

# Check if already has lookup_holding block
if "lookup_meta" not in text and "lookup_holding" in text:
    old_block_start = text.find("def holder_snapshot(card: Card)")
    old_block_end = text.find("\ndef _rub(", old_block_start)
    if old_block_start < 0 or old_block_end < 0:
        raise SystemExit("holder_snapshot bounds missing")
    new_block = '''def holder_snapshot(card: Card) -> dict[str, Any]:
    """Цифры по позиции: боевой портфель → Избранное → демо."""
    from .portfolio import lookup_meta

    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    paper = card.instrument_name or card.issuer_name or ticker
    meta = lookup_meta(ticker, card.issuer_name, card.instrument_name)
    real = meta.get("holding")
    total_real = float(meta.get("total") or 0)
    if real and meta.get("in_portfolio") and real.qty > 0:
        qty = int(real.qty) if float(real.qty).is_integer() else real.qty
        face = float(real.face or 1000)
        coupon = float(real.coupon_rub or 0)
        notional = float(real.value_rub) if real.value_rub else float(qty) * face
        portfolio_total = float(total_real) if total_real else notional
        next_coupon = float(qty) * coupon if coupon else 0.0
        share_pct = round(notional / portfolio_total * 100, 1) if portfolio_total else 0.0
        concentration = (
            "высокая" if share_pct >= 15 else
            "заметная" if share_pct >= 7 else
            "умеренная"
        )
        return {
            "ticker": real.ticker or ticker,
            "qty": qty,
            "face": int(face) if float(face).is_integer() else face,
            "notional_rub": round(notional, 2),
            "next_coupon_rub": round(next_coupon, 2),
            "portfolio_total_rub": round(portfolio_total, 2),
            "portfolio_share_pct": share_pct,
            "concentration": concentration,
            "demo": False,
            "in_portfolio": True,
            "in_favorites": True,
            "paper": real.name or paper,
        }

    if meta.get("in_favorites") and real:
        return {
            "ticker": real.ticker or ticker,
            "qty": 0,
            "face": 1000,
            "notional_rub": 0,
            "next_coupon_rub": 0,
            "portfolio_total_rub": round(total_real, 2) if total_real else 0,
            "portfolio_share_pct": 0.0,
            "concentration": "нет позиции",
            "demo": False,
            "in_portfolio": False,
            "in_favorites": True,
            "paper": real.name or paper,
        }

    demo = _DEMO_HOLDINGS.get(
        ticker, {"qty": 10, "face": 1000, "coupon_rub": 35, "portfolio_total_rub": 180000}
    )
    qty = int(demo["qty"])
    face = int(demo["face"])
    coupon = int(demo["coupon_rub"])
    portfolio_total = int(demo["portfolio_total_rub"])
    notional = qty * face
    next_coupon = qty * coupon
    share_pct = round(notional / portfolio_total * 100, 1) if portfolio_total else 0.0
    concentration = (
        "высокая" if share_pct >= 15 else
        "заметная" if share_pct >= 7 else
        "умеренная"
    )
    return {
        "ticker": ticker,
        "qty": qty,
        "face": face,
        "notional_rub": notional,
        "next_coupon_rub": next_coupon,
        "portfolio_total_rub": portfolio_total,
        "portfolio_share_pct": share_pct,
        "concentration": concentration,
        "demo": True,
        "in_portfolio": False,
        "in_favorites": False,
        "paper": paper,
    }

'''
    text = text[:old_block_start] + new_block + text[old_block_end:]

# for_you rules for favorites-only
old_fy = '''    if et in {"payment_default", "payment_delay", "technical_default"}:
        where = "в портфеле" if not snap.get("demo") else "в демо-портфеле"
        coupon_bit = (
            f"Ближайший купон по позиции ≈ {_rub(coupon)} ₽. "
            if coupon else ""
        )
        return (
            f"У вас {where} {qty} шт. {paper} "
            f"(≈ {_rub(notional)} ₽) — около {snap.get('portfolio_share_pct')}% портфеля. "
            f"{coupon_bit}"
            f"Событие про выплату: откройте бумагу, проверьте дату купона и новое сообщение эмитента. "
            f"Это не совет покупать или продавать."
        )
'''
new_fy = '''    if et in {"payment_default", "payment_delay", "technical_default"}:
        if snap.get("in_favorites") and not snap.get("in_portfolio") and not snap.get("demo"):
            return (
                f"{paper} есть в вашем Избранном. Сейчас позиции по бумаге в выгрузке нет — "
                f"событие всё равно важно: откройте выпуск, проверьте дату выплаты и статус. "
                f"Это не совет покупать или продавать."
            )
        where = "в портфеле" if snap.get("in_portfolio") else ("в демо-портфеле" if snap.get("demo") else "по бумаге")
        coupon_bit = (
            f"Ближайший купон по позиции ≈ {_rub(coupon)} ₽. "
            if coupon else ""
        )
        return (
            f"У вас {where} {qty} шт. {paper} "
            f"(≈ {_rub(notional)} ₽) — около {snap.get('portfolio_share_pct')}% портфеля. "
            f"{coupon_bit}"
            f"Событие про выплату: откройте бумагу, проверьте дату купона и новое сообщение эмитента. "
            f"Это не совет покупать или продавать."
        )
'''
if old_fy in text:
    text = text.replace(old_fy, new_fy, 1)
else:
    print("for_you block not exact — check manually")

# position_text
old_pt = '''    if snap.get("demo"):
        card.position_text = (
            f"В портфеле (демо): {snap['qty']} шт · ≈ {snap['notional_rub']} ₽ · "
            f"{snap['portfolio_share_pct']}% портфеля. "
            f"Подставьте боевой портфель: scripts/sync_my_portfolio.py"
        )
    else:
        card.position_text = (
            f"В вашем портфеле: {snap['qty']} шт · ≈ {snap['notional_rub']} ₽ · "
            f"{snap['portfolio_share_pct']}% портфеля."
        )
'''
new_pt = '''    if snap.get("in_portfolio"):
        card.position_text = (
            f"В вашем портфеле: {snap['qty']} шт · ≈ {snap['notional_rub']} ₽ · "
            f"{snap['portfolio_share_pct']}% портфеля."
        )
    elif snap.get("in_favorites"):
        card.position_text = (
            f"В Избранном: {snap.get('paper')}. Позиции в выгрузке сейчас нет — "
            f"радар всё равно следит, потому что бумага у вас в списке."
        )
    else:
        card.position_text = (
            f"В портфеле (демо): {snap['qty']} шт · ≈ {snap['notional_rub']} ₽ · "
            f"{snap['portfolio_share_pct']}% портфеля."
        )
'''
if old_pt in text:
    text = text.replace(old_pt, new_pt, 1)
else:
    print("position_text not exact")

p.write_text(text, encoding="utf-8")
print("pulse favorites wired")
