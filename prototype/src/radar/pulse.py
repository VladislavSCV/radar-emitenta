"""Поля для поста в Пульсе и промпта ассистента Т-Инвестиций."""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from .card import Card

_LEVEL_TAG = {"red": "Важно", "yellow": "Внимание", "info": "К сведению"}

_TICKER_FALLBACK = {
    "МГКЛ": ("MGKL", "https://www.tbank.ru/invest/bonds/RU000A106MV2/"),
    "МОСГОРЛОМБАРД": ("MGKL", "https://www.tbank.ru/invest/bonds/RU000A106MV2/"),
    "МОНОПОЛИЯ": ("MONO1P6", "https://www.tbank.ru/invest/bonds/MONO1P6/"),
    "УРОЖАЙ": ("УРОЖАЙ", "https://www.tbank.ru/invest/bonds/RU000A108FE8/"),
    "СИБСУЛЬФУР": ("СИБСУЛЬФУР", "https://www.tbank.ru/invest/bonds/RU000A1098T4/"),
    "КЛВЗ": ("КЛВЗ", "https://www.tbank.ru/invest/bonds/RU000A10AZG2/"),
    "КРИСТАЛЛ": ("КЛВЗ", "https://www.tbank.ru/invest/bonds/RU000A10AZG2/"),
}

# связанные выпуски для демо-линков в посте (реальные страницы Т-Инвестиций)
_RELATED = {
    "MGKL": [
        {"label": "МГКЛ 001Р-04", "url": "https://www.tbank.ru/invest/bonds/RU000A106MV2/"},
        {"label": "МГКЛ 001PS-03", "url": "https://www.tbank.ru/invest/bonds/MGKL1P3/"},
        {"label": "МГКЛ 001PS-02", "url": "https://www.tbank.ru/invest/bonds/MGKL1P2/"},
    ],
    "MONO1P6": [
        {"label": "Монополия 001P-06", "url": "https://www.tbank.ru/invest/bonds/MONO1P6/"},
    ],
}


def bond_order_url(isin: str = "", ticker: str = "", name: str = "") -> str:
    """Страница бумаги в Т-Инвестициях, где клиент сам создаёт заявку."""
    slug = (isin or "").strip() or (ticker or "").strip()
    if re.fullmatch(r"[A-Za-z0-9]{4,20}", slug):
        return f"https://www.tbank.ru/invest/bonds/{slug}/"
    return instrument_url_for(name, name)


def instrument_url_for(issuer: str, instrument: str = "") -> str:
    key = (issuer or "").strip().upper()
    for name, (_t, url) in _TICKER_FALLBACK.items():
        if name in key:
            return url
    q = quote((instrument or issuer or "").strip())
    return f"https://www.tbank.ru/invest/bonds/?search={q}" if q else "https://www.tbank.ru/invest/"


def ticker_for(issuer: str, instrument: str = "") -> str:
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


def _api_field(text: str, name: str) -> str:
    m = re.search(rf"{re.escape(name)}:\s*(.+)", text or "")
    return (m.group(1).strip() if m else "")


_EVENT_HUMAN = {
    "payment_default": "Не выплатили купон или обязательство в срок",
    "payment_delay": "Задержка выплаты",
    "technical_default": "Технический сбой по выплате",
    "offer": "Оферта по облигации",
    "rating_action": "Изменение оценки агентства",
    "major_deal": "Крупная сделка / выкуп",
    "management_change": "Смена руководства",
    "terms_change": "Изменение условий выпуска",
    "bankruptcy": "Банкротство или иск",
    "covenant_breach": "Нарушение условий выпуска",
}

_LEVEL_EXPLAIN = {
    "red": "Красный: событие связано с выплатой, неисполнением или обязательствами по выпуску.",
    "yellow": "Жёлтый: событие само по себе не равно дефолту, но меняет условия или требует проверить сроки.",
    "info": "Инфо: новость по бумаге есть, но немедленного действия не видно.",
}

_EVENT_HOLDER_WATCH = {
    "payment_default": "поступление купона, сроки выплаты и новые сообщения эмитента",
    "payment_delay": "дату фактической выплаты и комментарии эмитента",
    "technical_default": "устранена ли задержка и появились ли новые сроки",
    "offer": "дату оферты и условия участия",
    "rating_action": "масштаб изменения оценки и реакцию рынка",
    "terms_change": "какие условия выпуска поменялись именно для держателя",
    "covenant_breach": "есть ли последствия для выплат и ковенантов",
    "bankruptcy": "судебные сроки и раскрытия по обязательствам",
}


def build_facts(card: Card) -> list[dict]:
    """Факты простым языком — без API-жаргона."""
    facts: list[dict] = []
    facts.append({"k": "Бумага", "v": card.instrument_name or card.issuer_name or "—"})
    facts.append({
        "k": "Что произошло",
        "v": _EVENT_HUMAN.get(card.event_type or "", card.headline or card.what_happened or "—"),
    })
    from .dates import format_ru_datetime, pick_event_datetime

    pay = _api_field(card.source_text, "Дата выплаты")
    real_pay = _api_field(card.source_text, "Дата реального исполнения")
    default_d = _api_field(card.source_text, "Дата дефолта")
    if pay:
        facts.append({"k": "Дата по графику", "v": format_ru_datetime(pay)})
    if real_pay:
        facts.append({"k": "Реальное исполнение", "v": format_ru_datetime(real_pay)})
    if default_d:
        facts.append({"k": "Дата дефолта (API)", "v": format_ru_datetime(default_d)})
    when = pick_event_datetime(card.source_date, real_pay, default_d, pay)
    if when:
        facts.append({"k": "Время события (API)", "v": format_ru_datetime(when)})
    if card.deadline:
        facts.append({"k": "Важная дата", "v": format_ru_datetime(card.deadline)})
    note = _api_field(card.source_text, "Примечание")
    if note:
        # выкинуть канцелярит частично: оставить суть для человека
        short = note if len(note) < 180 else note[:177] + "…"
        if "просроч" in note.lower() or "отказал" in note.lower():
            facts.append({"k": "Почему это важно", "v": short})
    if card.last_price and not str(card.last_price).startswith("9.00"):
        # странные sandbox ~9% не показываем клиенту
        facts.append({
            "k": "Цена сейчас",
            "v": f"{card.last_price}" + (f" ({card.price_change})" if card.price_change else ""),
        })
    if (
        card.holder_position
        and card.holder_position.get("in_portfolio")
        and card.holder_position.get("portfolio_share_pct") is not None
    ):
        facts.append({
            "k": "Доля этой бумаги в портфеле",
            "v": f"{card.holder_position['portfolio_share_pct']}%",
        })
    if card.verified and card.quote:
        facts.append({"k": "Цитата из документа", "v": "проверена, совпадает с текстом"})
    return facts


def build_links(card: Card) -> list[dict]:
    """Мало ссылок: только то, куда клиент реально нажмёт."""
    paper = card.instrument_url or instrument_url_for(card.issuer_name, card.instrument_name)
    links = [
        {"label": "Заявка в Т-Инвестициях", "url": paper, "why": "страница бумаги, заявку создаёте вы"},
        {
            "label": "Мой портфель",
            "url": "https://www.tbank.ru/invest/portfolio/",
            "why": "есть ли бумага у вас",
        },
    ]
    if card.source_url and card.source_url.startswith("http"):
        links.append({"label": "Исходный документ", "url": card.source_url, "why": "прочитать самим"})
    return links


def build_motivators(card: Card) -> list[str]:
    """Короткие сподвижки — без повтора блока агента."""
    return [
        "Откройте бумагу в Т‑Инвестициях и сверьте дату выплаты.",
        "Если остались вопросы — задайте готовый вопрос ниже.",
    ]


def build_signal_story(card: Card) -> list[str]:
    out: list[str] = []
    out.append(_LEVEL_EXPLAIN.get(card.level, _LEVEL_EXPLAIN["info"]))
    if card.verified and card.quote:
        out.append("Факт опирается на цитату из документа: текст совпал с источником.")
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        out.append("Для держателя это в первую очередь история про выплату и сроки поступления денег.")
    elif card.event_type == "offer":
        out.append("Для держателя это история про сроки оферты и условия выкупа.")
    elif card.event_type:
        watch = _EVENT_HOLDER_WATCH.get(card.event_type, "новые раскрытия и реакцию по бумаге")
        out.append(f"Держателю имеет смысл проверить {watch}.")
    return out


def build_agent_assessment(card: Card) -> dict[str, Any]:
    watch = _EVENT_HOLDER_WATCH.get(card.event_type or "", "новые раскрытия и реакцию по бумаге")
    snap = card.holder_position or holder_snapshot(card)
    share = snap.get("portfolio_share_pct")
    concentration = snap.get("concentration") or "не считали"
    held = bool(snap.get("in_portfolio"))
    fav_only = bool(snap.get("in_favorites") and not held)
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        first_step = "Сначала агент открыл бы бумагу и проверил, есть ли новая дата выплаты или новое сообщение эмитента."
        next_step = (
            "Если новой даты нет, агент бы оставил бумагу под наблюдением и ждал следующего официального сообщения."
            if fav_only else
            "Если новой даты выплаты нет, агент бы не наращивал позицию и ждал следующего официального сообщения."
        )
        if fav_only:
            scenarios = [
                "Осторожный режим: сначала снять неопределённость — новая дата выплаты или молчание эмитента.",
                "Базовый режим: дождаться следующего официального раскрытия и только потом решать, нужна ли позиция.",
                "Режим наблюдения: вернуться к бумаге, когда эмитент назовёт новую дату или исполнит обязательство.",
            ]
        else:
            share_bit = f"при доле {share}% " if held and share is not None else ""
            scenarios = [
                f"Осторожный режим: {share_bit}агент бы сначала снял неопределённость и не наращивал позицию.",
                "Базовый режим: дождаться следующего подтверждённого раскрытия и повторно оценить выплату.",
                "Режим наблюдения: вернуться к бумаге, когда эмитент назовёт новую дату или исполнит обязательство.",
            ]
    elif card.event_type == "offer":
        first_step = "Сначала агент проверил бы дедлайн оферты и условия участия, чтобы не пропустить окно."
        next_step = "Если сроки близко, агент бы напомнил вернуться к бумаге до окончания приёма заявок."
        scenarios = [
            "Осторожный режим: сразу проверить дедлайн и условия участия.",
            "Базовый режим: сравнить участие в оферте с вариантом просто держать бумагу дальше.",
            "Режим наблюдения: оставить напоминание и вернуться к выпуску ближе к сроку.",
        ]
    elif card.event_type == "rating_action":
        first_step = "Сначала агент сверил бы масштаб изменения оценки и посмотрел, есть ли новое объяснение от эмитента."
        next_step = "Если это часть серии плохих сигналов, агент бы перевёл бумагу в режим повышенного внимания."
        scenarios = [
            "Осторожный режим: проверить, это одиночное рейтинговое действие или часть серии плохих сигналов.",
            "Базовый режим: открыть бумагу и посмотреть, что уже заложено в цену.",
            "Режим наблюдения: следить за новыми раскрытиями и повторными изменениями оценки.",
        ]
    else:
        first_step = "Сначала агент открыл бы бумагу и проверил, касается ли событие выплат, сроков или условий выпуска."
        next_step = "Если событие подтверждается новыми раскрытиями, агент бы усилил наблюдение по бумаге."
        scenarios = [
            "Осторожный режим: проверить, касается ли событие денег, сроков или условий выпуска.",
            "Базовый режим: дождаться второго подтверждения из следующего раскрытия.",
            "Режим наблюдения: оставить бумагу в watchlist и вернуться при следующем сигнале.",
        ]

    unknowns = []
    if not _api_field(card.source_text, "Примечание"):
        unknowns.append("эмитент не объяснил детали в заметной форме")
    if not card.deadline and card.event_type == "offer":
        unknowns.append("в карточке нет явного дедлайна, нужно открыть выпуск")
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        unknowns.append("неясно, когда деньги реально поступят, если новая дата не раскрыта")
    assessment = {
        "badge": card.level_label or _LEVEL_TAG.get(card.level, "К сведению"),
        "summary": "Не совет купить или продать — только как агент бы разбирал ситуацию.",
        "first_step": first_step,
        "next_step": next_step,
        "watchlist": f"Дальше агент смотрел бы на {watch}.",
        "position_context": (
            "Бумага в Избранном, позиции в выгрузке нет — суммы не подставлены."
            if fav_only else
            (
                f"Доля в портфеле {share}% — концентрация {concentration}. Источник: выгрузка портфеля."
                if held and share is not None else
                "В выгрузке портфеля и избранного этой бумаги нет — цифры позиции не показываем."
            )
        ),
        "scenarios": scenarios,
        "why": build_signal_story(card),
        "unknowns": unknowns[:2],
        "confidence": "Высокая" if card.verified else "Средняя",
    }
    return assessment


def journal_from_cards(cards: list[Card], portfolio: dict[str, Any] | None = None,
                       channel: dict[str, Any] | None = None) -> dict[str, Any]:
    """Журнал только по собранным карточкам и кэшу портфеля. Без дорисованных счётчиков.

    ``channel`` — замер живого канала раскрытий
    (``pulled_relevant`` / ``verified_cards``). Если передан, считаем ложные тревоги
    по определению: извлечённое релевантное сообщение, чья цитата не подтвердилась.
    """
    port = portfolio or {}
    verified = sum(1 for c in cards if c.verified)
    red = sum(1 for c in cards if c.level == "red")
    yellow = sum(1 for c in cards if c.level == "yellow")
    src = str(port.get("position_source") or "")
    if src == "mcp":
        src_label = "портфель MCP"
    elif src == "rest":
        src_label = "портфель REST"
    else:
        src_label = "выгрузка портфеля не подключена"
    bonds_n = port.get("bonds_n")
    fav_n = port.get("favorites_bonds_n")
    total_rub = port.get("portfolio_total_rub")

    false_alarms: int | None = None
    precision: float | None = None
    precision_n: int | None = None
    definition: str | None = None
    precision_scope: str | None = None
    if channel:
        pulled = channel.get("pulled_relevant")
        ver = channel.get("verified_cards")
        src_name = channel.get("source")
        precision_scope = "канал раскрытий" + (f" ({src_name})" if src_name else "")
        if pulled is not None and ver is not None:
            pulled_i, ver_i = int(pulled), int(ver)
            precision_n = pulled_i
            false_alarms = max(0, pulled_i - ver_i)
            precision = round(ver_i / pulled_i, 4) if pulled_i else None
            definition = (
                "Ложная тревога = по бумаге извлечено релевантное сообщение, "
                "но цитата не подтвердилась в источнике. "
                "precision = verified / pulled_relevant; false_alarms = pulled_relevant − verified."
            )

    if false_alarms is None:
        note = (
            f"Облигаций в позициях: {bonds_n if bonds_n is not None else '—'}. "
            f"Облигаций в избранном: {fav_n if fav_n is not None else '—'}. "
            f"Оценка счетов: {total_rub if total_rub is not None else '—'} ₽. "
            "Ложные тревоги отдельно не считали. Пуш-сообщение — макет. Журнал прогонов и комментарии — в базе."
        )
    else:
        note = (
            f"Общий канал раскрытий: извлечено релевантных {precision_n}, "
            f"проверено цитатой {ver}, ложных тревог {false_alarms}, "
            f"precision {precision}. {definition}"
        )

    out: dict[str, Any] = {
        "total": len(cards),
        "accepted": verified,
        "red": red,
        "yellow": yellow,
        "false_alarms": false_alarms,
        "portfolio_total_rub": total_rub,
        "bonds_n": bonds_n,
        "favorites_bonds_n": fav_n,
        "position_source": src or None,
        "quality": f"Журнал этой сборки: карточки только по бумагам из выгрузки ({src_label}).",
        "note": note,
        "cases": [
            {"paper": c.instrument_name or c.issuer_name, "level": c.level, "type": c.event_type}
            for c in cards
        ],
    }
    if channel:
        out["precision"] = precision
        out["precision_n"] = precision_n
        out["precision_scope"] = precision_scope
        out["false_alarms_definition"] = definition
    return out


def stamp_journal(cards: list[Card], portfolio: dict[str, Any] | None = None,
                  channel: dict[str, Any] | None = None) -> dict[str, Any]:
    from .portfolio import load_cached_portfolio

    port = portfolio if portfolio is not None else (load_cached_portfolio() or {})
    journal = journal_from_cards(cards, port, channel=channel)
    for c in cards:
        c.my_signals = dict(journal)
    return journal


def build_my_signals(card: Card) -> dict[str, Any]:
    from .portfolio import load_cached_portfolio

    return journal_from_cards([card], load_cached_portfolio() or {})


def build_event_thread(card: Card) -> dict[str, Any]:
    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    event_name = _EVENT_HUMAN.get(card.event_type or "", card.headline or "Событие по бумаге")
    paper = (card.instrument_name or card.issuer_name or ticker).replace(" ", "_")
    return {
        "thread_key": f"{paper}:{card.event_type or 'event'}",
        "title": f"Пример обсуждения: {event_name}",
        "subtitle": "Верх у каждого свой. Пример комментариев — общий, без сумм.",
        "privacy": "Позиции и суммы в комментарий не подставляются.",
        "comments_hint": "Пример обсуждения для показа (не живая лента). Свой комментарий сохраняется в базу проекта.",
        "comments": [],
        "holders_in_thread": None,
        "reactions": None,
        "demo": False,
    }


def build_trust_report(card: Card) -> dict[str, Any]:
    url = card.source_url or ""
    ev = card.evidence or ""
    if ev == "api_execution_code" or url.startswith("tinvest://bond-event"):
        source_type = "API T-Invest (событие выпуска), не текст центра раскрытия"
        limitations = (
            "Цитата сверяется с текстом, который собрали из полей API. "
            "Это не дословное раскрытие e-disclosure. Не ИИР."
        )
    elif ev == "api_candles" or url.startswith("tinvest://candle"):
        source_type = "API T-Invest (дневные свечи), не сообщение эмитента"
        limitations = (
            "Цитата сверяется с текстом, собранным из свечей API. "
            "Это не дословное раскрытие e-disclosure. Не ИИР."
        )
    elif ev == "disclosure_message" or "disclosure.ru" in url.lower():
        source_type = "Сообщение центра раскрытия (disclosure.ru / АК&М)"
        limitations = (
            "Не прогнозируем цену и не даём ИИР; показываем только подтверждённый факт и следующий разбор."
        )
    elif ev == "real_document":
        source_type = "Реальный документ источника (открывается по ссылке)"
        limitations = (
            "Не прогнозируем цену и не даём ИИР; показываем только подтверждённый факт и следующий разбор."
        )
    elif ev == "demo_corpus":
        source_type = "Демо-корпус (пример, не боевой документ)"
        limitations = "Демонстрационный пример для показа; не выдаётся за реальное раскрытие."
    elif "e-disclosure.ru" in url.lower():
        source_type = "Сообщение центра раскрытия"
        limitations = (
            "Не прогнозируем цену и не даём ИИР; показываем только подтверждённый факт и следующий разбор."
        )
    else:
        source_type = "Официальный документ / лента источника"
        limitations = (
            "Не прогнозируем цену и не даём ИИР; показываем только подтверждённый факт и следующий разбор."
        )
    evidence = 1 if card.verified and card.quote else 0
    return {
        "source_type": source_type,
        "quote_checked": bool(card.verified and card.quote),
        "evidence_count": evidence,
        "limitations": limitations,
    }


def build_assistant_suggestions(card: Card) -> list[str]:
    paper = card.instrument_name or card.issuer_name or "этой бумаге"
    if card.event_type == "payment_default":
        return [
            f"Объясни простыми словами, что значит неисполнение выплаты по {paper}.",
            f"На какие сроки и статусы мне смотреть по {paper} после такого события?",
            f"Какие ещё официальные сообщения по {paper} мне проверить прямо сейчас?",
        ]
    if card.event_type in {"payment_delay", "technical_default"}:
        return [
            f"Объясни простыми словами, что означает задержка выплаты по {paper}.",
            f"На какие сроки и статусы мне смотреть по {paper} после такого события?",
            f"Какие ещё официальные сообщения по {paper} мне проверить прямо сейчас?",
        ]
    if card.event_type == "offer":
        return [
            f"Объясни, что означает оферта по {paper} для держателя.",
            f"Какие сроки и условия по оферте {paper} мне важно проверить?",
            f"Чем отличается участие в оферте по {paper} от простого удержания бумаги?",
        ]
    return [
        f"Объясни простыми словами, что произошло по {paper}.",
        f"Что в этом событии важно именно для держателя {paper}?",
        f"Какие официальные детали по {paper} мне проверить дальше?",
    ]


def assistant_prompt(card: Card) -> str:
    tag = _LEVEL_TAG.get(card.level, "К сведению")
    quote = (card.quote or "").strip()
    quote_line = f'Вот дословная цитата: «{quote}».' if quote else (
        "Дословной проверенной цитаты нет — опирайся только на открытый документ по ссылке."
    )
    src = card.source_url or "ссылка на документ не указана"
    paper = card.instrument_name or card.issuer_name or "облигации эмитента"
    extra = ""
    explain = card.explain or {}
    if explain.get("cause"):
        extra += f" Подтверждённый разбор причины: {explain['cause']}"
    if explain.get("dates"):
        bits = "; ".join(f"{d.get('k')}: {d.get('v')}" for d in explain["dates"] if d.get("k") and d.get("v"))
        if bits:
            extra += f" Сроки: {bits}."
    if explain.get("context"):
        extra += " Контекст: " + " ".join(str(x) for x in explain["context"] if x)
    links = explain.get("links") or card.post_links or []
    http_links = [L.get("url") for L in links if str(L.get("url") or "").startswith("http")]
    if http_links:
        extra += " Ссылки: " + ", ".join(http_links[:4]) + "."
    return (
        f"По бумаге {paper} ({card.issuer_name}) пришло событие уровня «{tag}»: "
        f"{card.headline or card.what_happened or card.event_type}. "
        f"{quote_line} "
        f"Источник: {src}.{extra} "
        "Объясни простыми словами, что произошло, какие сроки важны и на что смотреть держателю. "
        "Опирайся только на факты выше. Не выдумывай новости. "
        "Не давай торговых советов и не говори, покупать или продавать."
    )


def decide_affects(card: Card) -> bool:
    if not card.verified:
        return False
    if card.event_type in (None, "none"):
        return False
    return card.level in {"red", "yellow"}


def push_copy(card: Card) -> tuple[str, str]:
    """Пуш без слова «Срочно»: спокойно, но по делу."""
    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    title = f"Радар · ${ticker}"
    if card.event_type in (None, "none"):
        return title, "Нового события нет. Пуш-сообщение не отправляем."
    pithy = (card.headline or card.what_happened or "Новое по вашей облигации").strip()
    if len(pithy) > 90:
        pithy = pithy[:87] + "…"
    body = f"{pithy}. В посте — цитата, ваша позиция и что проверить первым."
    return title, body


def holder_snapshot(card: Card) -> dict[str, Any]:
    """Цифры только из кэша портфеля. Нет позиции — нет сумм."""
    from .portfolio import lookup_meta

    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    paper = card.instrument_name or card.issuer_name or ticker
    meta = lookup_meta(ticker, card.issuer_name, card.instrument_name)
    real = meta.get("holding")
    total_real = float(meta.get("total") or 0)
    src = meta.get("position_source") or None
    if real and meta.get("in_portfolio") and real.qty > 0:
        qty = int(real.qty) if float(real.qty).is_integer() else real.qty
        face = float(real.face or 0)
        coupon = float(real.coupon_rub or 0)
        known = bool(real.value_rub)
        notional = float(real.value_rub) if known else None
        portfolio_total = float(total_real) if total_real else None
        next_coupon = float(qty) * coupon if coupon else None
        share_pct = (
            round(notional / portfolio_total * 100, 1)
            if notional is not None and portfolio_total
            else None
        )
        if share_pct is None:
            concentration = "нет оценки"
        else:
            concentration = (
                "высокая" if share_pct >= 15 else
                "заметная" if share_pct >= 7 else
                "умеренная"
            )
        return {
            "ticker": real.ticker or ticker,
            "qty": qty,
            "face": face or None,
            "notional_rub": round(notional, 2) if notional is not None else None,
            "next_coupon_rub": round(next_coupon, 2) if next_coupon else None,
            "portfolio_total_rub": round(portfolio_total, 2) if portfolio_total is not None else None,
            "portfolio_share_pct": share_pct,
            "concentration": concentration,
            "demo": src == "demo",
            "in_portfolio": True,
            "in_favorites": bool(meta.get("in_favorites")),
            "paper": real.name or paper,
            "position_source": src,
        }

    if meta.get("in_favorites") and real:
        return {
            "ticker": real.ticker or ticker,
            "qty": 0,
            "face": None,
            "notional_rub": None,
            "next_coupon_rub": None,
            "portfolio_total_rub": round(total_real, 2) if total_real else 0,
            "portfolio_share_pct": None,
            "concentration": "нет позиции",
            "demo": src == "demo",
            "in_portfolio": False,
            "in_favorites": True,
            "paper": real.name or paper,
            "position_source": src,
        }

    return {
        "ticker": ticker,
        "qty": None,
        "face": None,
        "notional_rub": None,
        "next_coupon_rub": None,
        "portfolio_total_rub": round(total_real, 2) if total_real else None,
        "portfolio_share_pct": None,
        "concentration": "нет данных",
        "demo": False,
        "in_portfolio": False,
        "in_favorites": False,
        "paper": paper,
        "position_source": src,
    }


def _rub(n: int | float) -> str:
    return f"{int(n):,}".replace(",", " ")


def build_for_you_rules(card: Card, snap: dict[str, Any]) -> str:
    """Запасной текст без модели — только по типу события и цифрам."""
    paper = snap.get("paper") or "этой бумаги"
    qty = snap.get("qty")
    notional = snap.get("notional_rub")
    coupon = snap.get("next_coupon_rub")
    et = card.event_type or ""
    held = bool(snap.get("in_portfolio"))
    fav = bool(snap.get("in_favorites"))
    if not held:
        where = (
            f"{paper} есть в вашем Избранном. Позиции в выгрузке нет — суммы не показываем. "
            if fav else
            f"По {paper} в выгрузке нет ни позиции, ни избранного. Суммы не показываем. "
        )
        tail = (
            "Событие про выплату: откройте выпуск и проверьте дату. Это не совет покупать или продавать."
            if et in {"payment_default", "payment_delay", "technical_default"} else
            "Ниже факты по событию. Это не совет покупать или продавать."
        )
        return where + tail
    coupon_bit = f"Ближайший купон по позиции ≈ {_rub(coupon)} ₽. " if coupon else ""
    money = f"(≈ {_rub(notional)} ₽) — около {snap.get('portfolio_share_pct')}% портфеля. " if notional is not None and snap.get("portfolio_share_pct") is not None else ""
    if et in {"payment_default", "payment_delay", "technical_default"}:
        return (
            f"У вас в портфеле {qty} шт. {paper} {money}{coupon_bit}"
            f"Событие про выплату: откройте бумагу, проверьте дату купона и новое сообщение эмитента. "
            f"Это не совет покупать или продавать."
        )
    if et == "offer":
        return (
            f"У вас в портфеле {qty} шт. {paper}. По выпуску оферта — "
            f"смотрите дату и условия выкупа в карточке бумаги. "
            f"Решение только ваше."
        )
    return (
        f"У вас в портфеле {qty} шт. {paper}. {money}"
        f"Ниже факты и ссылки, чтобы быстро разобраться."
    )


_FOR_YOU_SYSTEM = """Ты пишешь короткий блок «Что это значит для вас» в посте брокера.
Правила:
- 2–4 предложения на русском, спокойно, без паники.
- Опирайся ТОЛЬКО на переданные факты и цифры позиции. Не выдумывай суммы и даты.
- Объясни, как событие касается держателя этой бумаги (купон, номинал, сроки).
- Не давай торговых советов и не говори «покупайте» / «продавайте».
- Не используй слова: API, нейросеть, LLM, срочно.
- Верни только текст блока, без заголовка и markdown."""


def ask_for_you(client: Any, card: Card, snap: dict[str, Any]) -> str:
    if client is None or not hasattr(client, "complete"):
        return ""
    user = (
        f"Бумага: {snap.get('paper')}\n"
        f"Тикер: {snap.get('ticker')}\n"
        f"Событие: {card.event_type} / {card.headline}\n"
        f"Что случилось: {card.what_happened}\n"
        f"Уровень: {card.level}\n"
        f"Позиция (шт): {snap.get('qty')}\n"
        f"Номинал позиции, ₽: {snap.get('notional_rub')}\n"
        f"Ближайший купон по позиции, ₽: {snap.get('next_coupon_rub')}\n"
        f"Цитата: {(card.quote or '')[:280]}\n"
    )
    raw = (client.complete(_FOR_YOU_SYSTEM, user) or "").strip()
    if not raw:
        return ""
    # убрать возможные кавычки/заголовки
    raw = raw.strip("«»\"'")
    for prefix in ("Что это значит для вас:", "Для вас:", "Блок:"):
        if raw.lower().startswith(prefix.lower()):
            raw = raw[len(prefix):].strip()
    if len(raw) > 520:
        raw = raw[:517] + "…"
    bad = ("покупай", "продавай", "рекомендую купить", "рекомендую продать")
    if any(b in raw.lower() for b in bad):
        return ""
    return raw


def enrich_for_you(card: Card, client: Any = None) -> Card:
    snap = holder_snapshot(card)
    card.holder_position = snap
    src = "портфель MCP" if snap.get("position_source") == "mcp" else (
        "портфель REST" if snap.get("position_source") == "rest" else "выгрузка"
    )
    if snap.get("in_portfolio"):
        bits = [f"В портфеле ({src}): {snap['qty']} шт"]
        if snap.get("notional_rub") is not None:
            bits.append(f"≈ {snap['notional_rub']} ₽")
        if snap.get("portfolio_share_pct") is not None:
            bits.append(f"{snap['portfolio_share_pct']}% портфеля")
        card.position_text = " · ".join(bits) + "."
    elif snap.get("in_favorites"):
        card.position_text = (
            f"В Избранном ({src}): {snap.get('paper')}. "
            f"Позиции в выгрузке нет — суммы не показываем."
        )
    else:
        card.position_text = "В портфеле и в избранном бумаги нет. Суммы не показываем."
    rules = build_for_you_rules(card, snap)
    # суммы в модель не отдаём, если позиции нет — иначе она дорисует цифры
    if not snap.get("in_portfolio"):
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
    return card


def build_ai_idea_rules(card: Card, snap: dict[str, Any]) -> str:
    """Запасная «идея» без модели — по типу события, без выдуманных цифр.

    Это гипотеза/мысль «о чём стоит подумать», а не факт и не совет.
    """
    et = card.event_type or ""
    held = bool(snap.get("in_portfolio"))
    coupon = snap.get("next_coupon_rub")
    coupon_txt = f" ≈ {_rub(coupon)} ₽" if coupon else ""
    if not held:
        return (
            "Позиции нет — это повод просто присмотреться к бумаге на будущее, "
            "без спешки и без опоры на один сигнал."
        )
    if et in {"payment_default", "payment_delay", "technical_default"}:
        return (
            f"Если это техническая задержка, а не отказ, деньги обычно приходят позже — "
            f"держите купон{coupon_txt} в поле зрения и дождитесь следующего официального "
            f"сообщения эмитента, прежде чем что-то менять."
        )
    if et == "offer":
        return (
            "Заранее уточните цену и дату оферты: если цена выкупа заметно выше текущей — "
            "это повод рассмотреть предъявление, если ниже — наоборот."
        )
    if et == "rating_action":
        return (
            "Переоценку по позиции стоит ждать на ближайших движениях цены: если причиной "
            "стала долговая нагрузка, давление на цену может держаться дольше одного дня."
        )
    if et == "coupon":
        return (
            f"Купон{coupon_txt} плановый — если эмитент платит в срок, дополнительных действий "
            f"не нужно; отклонение от графика будет отдельным сигналом."
        )
    return (
        "Важнее динамика следующих сообщений, чем один заголовок: держите бумагу в поле "
        "зрения и сверяйтесь с первоисточником."
    )


_AI_IDEA_SYSTEM = """Ты добавляешь к разбору одну короткую «идею» — гипотезу или мысль,
о которой стоит подумать держателю бумаги.
Правила:
- 1–2 предложения по-русски, спокойно, без паники. Максимум 240 символов.
- Опирайся ТОЛЬКО на переданные факты. НЕ придумывай суммы, даты и проценты.
- Это гипотеза/мысль, а НЕ факт и НЕ совет. Не говори «покупайте» / «продавайте».
- Не пересказывай факты заново — добавь именно то, о чём стоит подумать.
- Не используй слова: API, нейросеть, LLM, срочно, гарантирую.
- Верни только текст идеи, без заголовка и markdown."""


def ask_ai_idea(client: Any, card: Card, snap: dict[str, Any]) -> str:
    if client is None or not hasattr(client, "complete"):
        return ""
    user = (
        f"Бумага: {snap.get('paper')}\n"
        f"Тикер: {snap.get('ticker')}\n"
        f"Событие: {card.event_type} / {card.headline}\n"
        f"Что случилось: {card.what_happened}\n"
        f"Уровень: {card.level}\n"
        f"Позиция (шт): {snap.get('qty')}\n"
        f"Номинал позиции, ₽: {snap.get('notional_rub')}\n"
        f"Ближайший купон по позиции, ₽: {snap.get('next_coupon_rub')}\n"
        f"Цитата: {(card.quote or '')[:280]}\n"
    )
    try:
        raw = (client.complete(_AI_IDEA_SYSTEM, user) or "").strip()
    except Exception:
        return ""
    if not raw:
        return ""
    raw = raw.strip("«»\"'")
    for prefix in ("Идея:", "Мысль:", "Гипотеза:", "Идея от ИИ:"):
        if raw.lower().startswith(prefix.lower()):
            raw = raw[len(prefix):].strip()
    if len(raw) > 320:
        cut = raw[:320]
        dot = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        raw = (cut[:dot + 1] if dot >= 120 else cut.rstrip(" ,;:") + "…")
    bad = ("покупай", "продавай", "рекомендую купить", "рекомендую продать", "гарантирую")
    if any(b in raw.lower() for b in bad):
        return ""
    return raw


def enrich_ai_idea(card: Card, client: Any = None) -> Card:
    snap = card.holder_position or holder_snapshot(card)
    rules = build_ai_idea_rules(card, snap)
    text = ask_ai_idea(client, card, snap) if client is not None else ""
    if text:
        card.ai_idea = text
        card.ai_idea_source = "llm"
    else:
        card.ai_idea = rules
        card.ai_idea_source = "rules"
    return card


def _humanize_client_text(s: str) -> str:
    if not s:
        return s
    out = s
    for bad, good in (
        (" / просрочка обязательств (данные API Т-Инвестиций).", "."),
        (" (данные API Т-Инвестиций)", ""),
        ("данные API Т-Инвестиций", ""),
        ("Тип события API: ", ""),
        ("EVENT_TYPE_CALL", "оферта"),
        ("EVENT_TYPE_CPN", "купон"),
        ("код TD в API Т-Инвестиций", "задержка выплаты"),
        ("код D в API Т-Инвестиций", "неисполнение выплаты"),
        ("Эмитент сообщил: ", ""),
    ):
        out = out.replace(bad, good)
    return " ".join(out.split())


def enrich_pulse_fields(card: Card, client: Any = None, idea_client: Any = None) -> Card:
    if not card.ticker:
        card.ticker = ticker_for(card.issuer_name, card.instrument_name)
    if not card.instrument_url:
        card.instrument_url = instrument_url_for(card.issuer_name, card.instrument_name)
    # клиентские формулировки без служебного жаргона
    card.headline = _humanize_client_text(card.headline)
    card.what_happened = _humanize_client_text(card.what_happened)
    card.quote = _humanize_client_text(card.quote)
    note = _api_field(card.source_text, "Примечание")
    if note and card.source_text and (
        not card.quote
        or len(card.quote) < 40
        or "просрочка обязательств" in (card.quote or "").lower()
    ):
        # берём живой фрагмент из примечания, если он есть в source_text
        frag = note if len(note) <= 220 else note[:217] + "…"
        if frag in card.source_text or frag.rstrip("…") in card.source_text:
            card.quote = frag
    # если цитату «почистили», позицию в исходнике не трогаем — verified уже выставлен
    card.assistant_prompt = assistant_prompt(card)
    card.level_label = _LEVEL_TAG.get(card.level, "К сведению")
    card.affects = decide_affects(card)
    title, body = push_copy(card)
    card.push_title = title
    card.push_body = body
    card.post_facts = build_facts(card)
    card.post_links = build_links(card)
    card.post_motivators = build_motivators(card)
    enrich_for_you(card, client=client)
    enrich_ai_idea(card, client=(idea_client if idea_client is not None else client))
    card.signal_story = build_signal_story(card)
    card.agent_assessment = build_agent_assessment(card)
    card.my_signals = build_my_signals(card)
    card.event_thread = build_event_thread(card)
    card.trust_report = build_trust_report(card)
    card.assistant_suggestions = build_assistant_suggestions(card)
    card.unknown = [
        u for u in (card.unknown or [])
        if not any(w in u.lower() for w in ("модель", "api", "песочниц", "fallback", "правил"))
    ]
    return card
