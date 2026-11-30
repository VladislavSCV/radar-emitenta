from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "radar" / "pulse.py"
text = p.read_text(encoding="utf-8")

old = """_DEMO_HOLDINGS = {
    "MGKL": {"qty": 30, "face": 1000, "coupon_rub": 42, "portfolio_total_rub": 210000},
}"""
new = """_DEMO_HOLDINGS = {
    "MGKL": {"qty": 30, "face": 1000, "coupon_rub": 42, "portfolio_total_rub": 210000},
    "УРОЖАЙ": {"qty": 20, "face": 1000, "coupon_rub": 38, "portfolio_total_rub": 210000},
    "СИБСУЛЬФУР": {"qty": 15, "face": 1000, "coupon_rub": 40, "portfolio_total_rub": 210000},
    "КЛВЗ": {"qty": 25, "face": 1000, "coupon_rub": 36, "portfolio_total_rub": 210000},
}"""
if old not in text:
    raise SystemExit("demo holdings block not found")
text = text.replace(old, new, 1)

old2 = """_TICKER_FALLBACK = {
    "МГКЛ": ("MGKL", "https://www.tbank.ru/invest/bonds/RU000A106MV2/"),
    "МОСГОРЛОМБАРД": ("MGKL", "https://www.tbank.ru/invest/bonds/RU000A106MV2/"),
}"""
new2 = """_TICKER_FALLBACK = {
    "МГКЛ": ("MGKL", "https://www.tbank.ru/invest/bonds/RU000A106MV2/"),
    "МОСГОРЛОМБАРД": ("MGKL", "https://www.tbank.ru/invest/bonds/RU000A106MV2/"),
    "УРОЖАЙ": ("УРОЖАЙ", "https://www.tbank.ru/invest/bonds/RU000A108FE8/"),
    "СИБСУЛЬФУР": ("СИБСУЛЬФУР", "https://www.tbank.ru/invest/bonds/RU000A1098T4/"),
    "КЛВЗ": ("КЛВЗ", "https://www.tbank.ru/invest/bonds/RU000A10AZG2/"),
    "КРИСТАЛЛ": ("КЛВЗ", "https://www.tbank.ru/invest/bonds/RU000A10AZG2/"),
}"""
if old2 not in text:
    raise SystemExit("ticker fallback not found")
text = text.replace(old2, new2, 1)

old3 = """def ticker_for(issuer: str, instrument: str = "") -> str:
    key = (issuer or "").strip().upper()
    for name, (ticker, _url) in _TICKER_FALLBACK.items():
        if name in key:
            return ticker
    raw = (instrument or issuer or "BOND").strip()
    return raw.split()[0][:12].upper() or "BOND"
"""
new3 = """def ticker_for(issuer: str, instrument: str = "") -> str:
    key = (issuer or "").strip().upper()
    for name, (ticker, _url) in _TICKER_FALLBACK.items():
        if name in key:
            return ticker
    key2 = (instrument or "").strip().upper()
    for name, (ticker, _url) in _TICKER_FALLBACK.items():
        if name in key2:
            return ticker
    raw = (instrument or issuer or "BOND").strip()
    return raw.split()[0][:12].upper() or "BOND"
"""
if old3 not in text:
    raise SystemExit("ticker_for not found")
text = text.replace(old3, new3, 1)

# enrich event thread comments
old4 = """def build_event_thread(card: Card) -> dict[str, Any]:
    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    event_name = _EVENT_HUMAN.get(card.event_type or "", card.headline or "Событие по бумаге")
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        comments = [
            "Сначала бы проверил, появилась ли новая дата выплаты или пояснение эмитента.",
            "Если это не разовая техошибка, следил бы за следующими раскрытиями по выпуску.",
        ]
    elif card.event_type == "offer":
        comments = [
            "Главное тут не пропустить дедлайн и понять, что выгоднее: участвовать или держать дальше.",
            "Без даты и условий оферты обсуждать мало смысла — сначала открыть выпуск.",
        ]
    else:
        comments = [
            "Смотрел бы на следующее раскрытие, чтобы понять, это разовый шум или серия сигналов.",
            "Полезно сравнить новость с тем, что уже заложено в цену бумаги.",
        ]
    return {
        "thread_key": f"{ticker}:{card.event_type or 'event'}",
        "title": f"Общее обсуждение: {event_name}",
        "subtitle": "Персональный верх поста у каждого свой, обсуждение события общее.",
        "privacy": "Позиции и суммы не показываются автоматически.",
        "comments_hint": "Здесь держатели этой бумаги могут обсудить событие и обменяться наблюдениями.",
        "comments": comments,
    }
"""
new4 = """def build_event_thread(card: Card) -> dict[str, Any]:
    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    event_name = _EVENT_HUMAN.get(card.event_type or "", card.headline or "Событие по бумаге")
    paper = card.instrument_name or card.issuer_name or ticker
    holders = 128 if card.level == "red" else 64
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        comments = [
            f"У меня тоже {paper}. Сначала смотрю, есть ли новая дата выплаты.",
            "Важно не паниковать: сначала цитата и факт, потом уже решение.",
            "Если эмитент молчит дольше пары дней — это уже другой уровень внимания.",
            "Кто-то сверял с другими выпусками того же эмитента?",
        ]
    elif card.event_type == "offer":
        comments = [
            f"По {paper} главное — не пропустить дедлайн оферты.",
            "Без условий участия обсуждать бессмысленно: сначала открыть выпуск.",
            "Кто уже смотрел, это put или call и до какой даты окно?",
        ]
    else:
        comments = [
            f"По {paper} пока больше вопросов, чем ясности.",
            "Смотрел бы на следующее официальное раскрытие, а не на шум в ленте.",
            "Полезно сравнить новость с тем, что уже заложено в цену.",
        ]
    return {
        "thread_key": f"{ticker}:{card.event_type or 'event'}",
        "title": f"Общее обсуждение: {event_name}",
        "subtitle": "Персональный верх поста у каждого свой, обсуждение события общее.",
        "privacy": "Позиции и суммы не показываются автоматически.",
        "comments_hint": "Здесь держатели этой бумаги могут обсудить событие и обменяться наблюдениями.",
        "comments": comments,
        "holders_in_thread": holders,
        "reactions": {"useful": holders // 3, "watching": holders // 2, "questions": max(3, holders // 10)},
    }
"""
if old4 not in text:
    raise SystemExit("event_thread block not found")
text = text.replace(old4, new4, 1)

p.write_text(text, encoding="utf-8")
print("patched pulse.py")
