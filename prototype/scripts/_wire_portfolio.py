from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "radar" / "pulse.py"
text = p.read_text(encoding="utf-8")

old = '''def holder_snapshot(card: Card) -> dict[str, Any]:
    """Цифры по позиции: расчёт. В демо — заготовка; в проде — из портфеля банка."""
    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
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
        "demo": ticker in _DEMO_HOLDINGS,
        "paper": card.instrument_name or card.issuer_name or ticker,
    }
'''

new = '''def holder_snapshot(card: Card) -> dict[str, Any]:
    """Цифры по позиции: сначала боевой кэш `data/my_portfolio.json`, иначе демо."""
    from .portfolio import lookup_holding

    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    paper = card.instrument_name or card.issuer_name or ticker
    real, total_real = lookup_holding(ticker, card.issuer_name, card.instrument_name)
    if real and real.qty > 0:
        qty = int(real.qty) if float(real.qty).is_integer() else real.qty
        face = float(real.face or 1000)
        coupon = float(real.coupon_rub or 0)
        # стоимость позиции из портфеля предпочтительнее номинала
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
        "paper": paper,
    }
'''

if old not in text:
    raise SystemExit("holder_snapshot not found")
text = text.replace(old, new, 1)

# for_you rules: demo wording
text = text.replace(
    'f"У вас в демо-портфеле {qty} шт. {paper} "',
    'f"У вас {\'в портфеле\' if not snap.get(\'demo\') else \'в демо-портфеле\'} {qty} шт. {paper} "',
)
# that might be ugly - fix properly
old2 = '''    if et in {"payment_default", "payment_delay", "technical_default"}:
        return (
            f"У вас {\'в портфеле\' if not snap.get(\'demo\') else \'в демо-портфеле\'} {qty} шт. {paper} "
            f"(номинал ≈ {_rub(notional)} ₽). Ближайший купон по позиции "
            f"≈ {_rub(coupon)} ₽ — это около {snap.get('portfolio_share_pct')}% портфеля. "
            f"Событие про выплату: откройте бумагу, проверьте дату купона и новое сообщение эмитента. "
            f"Это не совет покупать или продавать."
        )
'''
# Wait - the previous replace already mangled. Read and fix.
p.write_text(text, encoding="utf-8")
print("holder_snapshot wired")
