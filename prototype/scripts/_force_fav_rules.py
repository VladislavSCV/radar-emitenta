from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "radar" / "pulse.py"
text = p.read_text(encoding="utf-8")
old = '''    llm_text = ask_for_you(client, card, snap)
    rules = build_for_you_rules(card, snap)
    # LLM иногда обрезает мысль — для демо берём правила, если текст слабый
    ends_ok = llm_text.rstrip().endswith((".", "!", "?")) if llm_text else False
    has_pos = any(w in (llm_text or "").lower() for w in ("шт", "позици", "портфел", "купон"))
    # обрезанные LLM-тексты часто заканчиваются на «:» / без точки / рвутся на полуслове
    weak = (not llm_text) or (len(llm_text) < 120) or (not ends_ok) or (not has_pos) or llm_text.rstrip().endswith((":", ";", ","))
    if llm_text and not weak:
        card.for_you = llm_text
        card.for_you_source = "llm"
    else:
        card.for_you = rules
        card.for_you_source = "rules"
'''
new = '''    rules = build_for_you_rules(card, snap)
    # для Избранного без позиции всегда правила — LLM путается с qty=0
    if snap.get("in_favorites") and not snap.get("in_portfolio"):
        card.for_you = rules
        card.for_you_source = "rules"
    else:
        llm_text = ask_for_you(client, card, snap)
        ends_ok = llm_text.rstrip().endswith((".", "!", "?")) if llm_text else False
        has_pos = any(w in (llm_text or "").lower() for w in ("шт", "позици", "портфел", "купон"))
        weak = (not llm_text) or (len(llm_text) < 120) or (not ends_ok) or (not has_pos) or llm_text.rstrip().endswith((":", ";", ","))
        if llm_text and not weak:
            card.for_you = llm_text
            card.for_you_source = "llm"
        else:
            card.for_you = rules
            card.for_you_source = "rules"
'''
if old not in text:
    raise SystemExit("enrich for_you block missing")
# also ensure favorites for_you rules exist
if "есть в вашем Избранном" not in text:
    # inject into build_for_you_rules
    marker = '    if et in {"payment_default", "payment_delay", "technical_default"}:\n'
    idx = text.find(marker)
    if idx < 0:
        raise SystemExit("et marker missing")
    inject = '''    if et in {"payment_default", "payment_delay", "technical_default"}:
        if snap.get("in_favorites") and not snap.get("in_portfolio") and not snap.get("demo"):
            return (
                f"{paper} есть в вашем Избранном. Сейчас позиции по бумаге в выгрузке нет — "
                f"событие всё равно важно: откройте выпуск, проверьте дату выплаты и статус. "
                f"Это не совет покупать или продавать."
            )
'''
    # if old block starts with where = 
    rest = text[idx:]
    if "есть в вашем Избранном" not in rest[:500]:
        # replace first lines of the if et block
        old2 = '''    if et in {"payment_default", "payment_delay", "technical_default"}:
        where = "в портфеле" if not snap.get("demo") else "в демо-портфеле"
'''
        # try current variants
        if 'where = "в портфеле" if not snap.get("demo")' in text or 'where = "в портфеле" if snap.get("in_portfolio")' in text:
            pass
        # force prepend favorites branch after the if et line
        text = text[:idx] + inject + text[idx + len(marker):]
        # that duplicates if et - fix by removing the bare marker we left
        # Actually inject includes the if et line, and we kept old if et - BAD
        raise SystemExit("need manual favorites for_you")

p.write_text(text.replace(old, new, 1) if old in text else text, encoding="utf-8")
# re-read and do clean replace
text = Path(p).read_text(encoding="utf-8")
if old in text:
    text = text.replace(old, new, 1)
    Path(p).write_text(text, encoding="utf-8")
    print("forced fav rules")
else:
    # maybe already partially changed
    if "для Избранного без позиции всегда правила" in text:
        print("already forced")
    else:
        raise SystemExit("could not patch for_you enrich")

# ensure favorites copy in rules
text = Path(p).read_text(encoding="utf-8")
if "есть в вашем Избранном" not in text:
    old3 = '''    if et in {"payment_default", "payment_delay", "technical_default"}:
        where = "в портфеле" if snap.get("in_portfolio") else ("в демо-портфеле" if snap.get("demo") else "по бумаге")
'''
    old3b = '''    if et in {"payment_default", "payment_delay", "technical_default"}:
        where = "в портфеле" if not snap.get("demo") else "в демо-портфеле"
'''
    insert = '''    if et in {"payment_default", "payment_delay", "technical_default"}:
        if snap.get("in_favorites") and not snap.get("in_portfolio") and not snap.get("demo"):
            return (
                f"{paper} есть в вашем Избранном. Сейчас позиции по бумаге в выгрузке нет — "
                f"событие всё равно важно: откройте выпуск, проверьте дату выплаты и статус. "
                f"Это не совет покупать или продавать."
            )
        where = "в портфеле" if snap.get("in_portfolio") else ("в демо-портфеле" if snap.get("demo") else "по бумаге")
'''
    if old3 in text:
        text = text.replace(old3, insert, 1)
    elif old3b in text:
        text = text.replace(old3b, insert, 1)
    else:
        # dump snippet
        i = text.find('if et in {"payment_default"')
        print(repr(text[i:i+250]))
        raise SystemExit("for_you rules header not found")
    Path(p).write_text(text, encoding="utf-8")
    print("favorites for_you copy added")
else:
    print("favorites for_you copy ok")
