"""Акции из избранного: сигнал только по двум последним дневным закрытиям."""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from .card import Card, text_sha256
from .dates import format_ru_datetime
from .freshness import parse_day, share_day_fresh
from .notify import card_open_url, push_text, send_telegram
from .pulse import enrich_pulse_fields
from .quote import verify_quote
from .tinvest import SandboxClient, ShareDividend


def rounded_move(prev: float, last: float) -> float:
    if not prev:
        return 0.0
    return round((last - prev) / prev * 100, 2)


def share_level(pct: float) -> str | None:
    """Акция. None — тише порога. red при −5% и ниже, yellow от ±3%."""
    if pct <= -5:
        return "red"
    if pct <= -3 or pct >= 3:
        return "yellow"
    return None


def fx_level(pct: float) -> str | None:
    """Валюта. Дневной ход меньше, чем у акции: red от −2%, yellow от ±1%."""
    if pct <= -2:
        return "red"
    if pct <= -1 or pct >= 1:
        return "yellow"
    return None


def price_level(pct: float, market: str) -> str | None:
    if market == "fx":
        return fx_level(pct)
    return share_level(pct)


def fmt_px(value: float) -> str:
    if abs(value) >= 1:
        return f"{value:.2f}"
    return f"{value:.4f}"


def share_fingerprint(ticker: str, day: str, pct: float, market: str = "share") -> str:
    """Ключ пуша: тикер + день свечи + направление.

    Микросдвиг процента (3.47 → 3.25) не должен открывать новый Telegram.
    """
    direction = "down" if pct < 0 else "up"
    return f"{market}|{(ticker or '').upper()}|{_day(day)}|{direction}"


def share_day_notice_key(ticker: str, day: str, market: str = "share") -> str:
    """Замок на один TG-пуш по бумаге за день свечи (даже при смене формата fingerprint)."""
    return f"tg|{market}|{(ticker or '').upper()}|{_day(day)}"


def price_sentence(prev: float, last: float, pct: float) -> str:
    return (
        f"Цена изменилась с {fmt_px(prev)} до {fmt_px(last)}, "
        f"изменение {pct:+.2f}%."
    )


def candle_source_text(name: str, ticker: str, day: str, prev: float, last: float, pct: float) -> str:
    sentence = price_sentence(prev, last, pct)
    return (
        f"Бумага: {name} ({ticker}).\n"
        f"Источник: дневные свечи T-Invest, не центр раскрытия.\n"
        f"Дата последней свечи: {day}.\n"
        f"Предыдущее закрытие: {fmt_px(prev)}.\n"
        f"Последнее закрытие: {fmt_px(last)}.\n"
        f"{sentence}"
    )


def favorite_markets(port: dict | None) -> list[tuple[dict[str, Any], str]]:
    """Акции и валюты из избранного. Фонды не берём."""
    out: list[tuple[dict[str, Any], str]] = []
    seen: set[str] = set()
    for row in (port or {}).get("favorites") or []:
        kind = str(row.get("instrument_type") or "").upper()
        if "CURRENCY" in kind:
            market = "fx"
        elif "SHARE" in kind:
            market = "share"
        else:
            continue
        ticker = str(row.get("ticker") or "").strip()
        if not ticker or ticker.upper() in seen:
            continue
        seen.add(ticker.upper())
        out.append((row, market))
    return out


def favorite_shares(port: dict | None) -> list[dict[str, Any]]:
    return [row for row, market in favorite_markets(port) if market == "share"]


def _day(raw: str) -> str:
    return str(raw or "")[:10]


def _parse_iso_day(raw: str) -> date | None:
    s = _day(raw)
    if len(s) != 10:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _near_days(a: str, b: str, max_days: int) -> bool:
    da, db = _parse_iso_day(a), _parse_iso_day(b)
    if not da or not db:
        return False
    return abs((da - db).days) <= max_days


def match_dividend_for_move(
    *,
    day: str,
    prev_day: str,
    prev: float,
    pct: float,
    dividends: list[ShareDividend],
) -> ShareDividend | None:
    """Дивидендный гэп только если даты API совпали с свечой и цена упала."""
    if pct >= 0 or not dividends:
        return None
    hits: list[tuple[int, ShareDividend]] = []
    for row in dividends:
        if (row.dividend_type or "").lower() == "cancelled":
            continue
        record = _day(row.record_date)
        last_buy = _day(row.last_buy_date)
        score = 100
        if day and record and day == record:
            score = 0
        elif day and last_buy and day == last_buy:
            score = 1
        elif prev_day and last_buy and prev_day == last_buy:
            score = 2
        elif day and record and _near_days(day, record, 1):
            score = 3
        elif day and last_buy and _near_days(day, last_buy, 2):
            score = 4
        else:
            continue
        if row.amount and prev > 0:
            expected = -100.0 * float(row.amount) / prev
            # падение хотя бы наполовину от размера дивиденда — иначе даты совпали случайно
            if pct > expected * 0.35:
                continue
        hits.append((score, row))
    if not hits:
        return None
    hits.sort(key=lambda item: item[0])
    return hits[0][1]


def build_price_explain(
    *,
    name: str,
    ticker: str,
    day: str,
    prev_day: str,
    prev: float,
    last: float,
    pct: float,
    level_label: str,
    market: str,
    instrument_url: str,
    dividend: ShareDividend | None,
) -> dict[str, Any]:
    """Структура поста. Без неподтверждённых новостей и без ИИР."""
    direction = "снизилась" if pct < 0 else "выросла"
    unit = "₽" if market != "fx" else ""
    what = (
        f"По {name} ({ticker}) дневная цена {direction}: "
        f"с {fmt_px(prev)}{unit} до {fmt_px(last)}{unit} ({pct:+.2f}%). "
        f"Уровень «{level_label}» — ход за день перешёл порог сигнала."
    )
    cause = ""
    dates: list[dict[str, str]] = []
    context: list[str] = []
    links: list[dict[str, str]] = [
        {
            "label": f"Страница {ticker} в Т‑Инвестициях",
            "url": instrument_url,
            "why": "сверить цену и календарь сами",
        }
    ]
    if dividend is not None:
        amount = dividend.amount
        amount_txt = f"{fmt_px(amount)} {dividend.currency or 'rub'}" if amount is not None else "сумма в API не указана"
        record = _day(dividend.record_date)
        last_buy = _day(dividend.last_buy_date)
        payment = _day(dividend.payment_date)
        declared = _day(dividend.declared_date)
        cause = (
            f"По календарю дивидендов T-Invest на эти даты приходится корпоративное событие выплаты: "
            f"{amount_txt} на акцию. "
        )
        if record:
            cause += f"Дата фиксации реестра — {format_ru_datetime(record)}. "
        if last_buy:
            cause += f"Последний день покупки, чтобы попасть в реестр, — {format_ru_datetime(last_buy)}. "
        cause += (
            "В такие дни цена часто снижается примерно на размер выплаты (дивидендный гэп)."
        )
        if record:
            dates.append({"k": "Фиксация реестра", "v": format_ru_datetime(record)})
        if last_buy:
            dates.append({"k": "Последний день покупки под дивиденд", "v": format_ru_datetime(last_buy)})
        if payment:
            dates.append({"k": "Дата выплаты дивиденда", "v": format_ru_datetime(payment)})
            context.append(f"Выплата дивиденда по календарю T-Invest назначена на {format_ru_datetime(payment)}.")
        if declared:
            context.append(f"Дата объявления дивиденда в API: {format_ru_datetime(declared)}.")
        if amount is not None and prev > 0:
            share_pct = 100.0 * float(amount) / prev
            context.append(
                f"Размер дивиденда ≈ {share_pct:.2f}% от предыдущего закрытия {fmt_px(prev)}{unit}."
            )
        links.append({
            "label": "Календарь дивидендов T-Invest (через карточку бумаги)",
            "url": instrument_url,
            "why": "первичный источник дат и суммы в нашем разборе",
        })
    else:
        cause = (
            "Подтверждённой причины в календаре дивидендов T-Invest на эти даты нет. "
            "Падение или рост могли быть из‑за новостей, рынка или других событий — "
            "мы их не подставляем без источника."
        )
        context.append(
            "Контекст из API ограничен: других корпоративных событий в этот разбор не добавляли."
        )
    dates.insert(0, {"k": "Дата свечи сигнала", "v": format_ru_datetime(day) or day})
    if prev_day:
        dates.insert(1, {"k": "Предыдущее закрытие", "v": format_ru_datetime(prev_day) or prev_day})
    if dividend is not None:
        last_buy = _day(dividend.last_buy_date)
        record = _day(dividend.record_date)
        payment = _day(dividend.payment_date)
        check_bits = []
        if last_buy:
            check_bits.append(f"last buy {format_ru_datetime(last_buy)}")
        if record:
            check_bits.append(f"реестр {format_ru_datetime(record)}")
        check_line = " и ".join(check_bits) if check_bits else "даты last buy / реестра"
        pay_line = (
            f"Затем посмотрите дату выплаты ({format_ru_datetime(payment)}) на странице бумаги."
            if payment else
            "Затем откройте страницу бумаги и сверьте календарь дивидендов."
        )
        next_step = (
            f"После факта цены первым шагом проверьте, были ли у вас акции на {check_line} — "
            f"от этого зависит, относится ли гэп к вашей позиции. "
            f"{pay_line} "
            "Дальше — кнопки «Открыть бумагу» и «Спросить AI об этом». "
            "Это разбор факта, не рекомендация сделки."
        )
    else:
        next_step = (
            "После факта цены первым шагом откройте страницу бумаги и проверьте, "
            "нет ли свежей новости или сообщения эмитента. "
            "Если нужно разобрать детали — «Спросить AI об этом». "
            "Это разбор факта, не рекомендация сделки."
        )
    return {
        "what": what,
        "cause": cause,
        "dates": dates,
        "context": context,
        "next_step": next_step,
        "links": links,
        "cause_kind": "dividend_gap" if dividend is not None else "unknown",
        "source": "T-Invest GetCandles + GetDividends" if dividend is not None else "T-Invest GetCandles",
    }


def build_share_card(
    *,
    name: str,
    ticker: str,
    instrument_id: str,
    day: str,
    prev: float,
    last: float,
    pct: float,
    market: str = "share",
    prev_day: str = "",
    dividends: list[ShareDividend] | None = None,
) -> Card | None:
    level = price_level(pct, market)
    if level is None:
        return None
    source = candle_source_text(name, ticker, day, prev, last, pct)
    quote = price_sentence(prev, last, pct)
    checked = verify_quote(quote, source)
    if not checked.ok:
        return None
    direction = "снизилась" if pct < 0 else "выросла"
    headline = f"Цена {direction} на {abs(pct):.2f}%"
    level_label = "Важно" if level == "red" else "Внимание"
    instrument_url = (
        f"https://www.tbank.ru/invest/currencies/{ticker}/"
        if market == "fx"
        else f"https://www.tbank.ru/invest/stocks/{ticker}/"
    )
    dividend = None
    if market == "share":
        dividend = match_dividend_for_move(
            day=day,
            prev_day=prev_day,
            prev=prev,
            pct=pct,
            dividends=dividends or [],
        )
    explain = build_price_explain(
        name=name,
        ticker=ticker,
        day=day,
        prev_day=prev_day,
        prev=prev,
        last=last,
        pct=pct,
        level_label=level_label,
        market=market,
        instrument_url=instrument_url,
        dividend=dividend,
    )
    unknown = []
    if explain.get("cause_kind") != "dividend_gap":
        unknown.append("Причина движения цены по календарю дивидендов T-Invest не подтверждена")
    card = Card(
        issuer_name=name,
        instrument_name=name,
        ticker=ticker,
        level=level,
        level_label=level_label,
        event_type="price_move",
        headline=headline,
        what_happened=explain["what"],
        quote=quote,
        quote_position={"start": checked.start, "end": checked.end},
        source_url=instrument_url,
        source_date=day,
        source_text=source,
        sha256=text_sha256(source),
        verified=True,
        evidence="api_candles",
        affects=True,
        last_price=fmt_px(last),
        instrument_url=instrument_url,
        unknown=unknown,
        explain=explain,
        deadline=_day((dividend.payment_date if dividend else "") or ""),
    )
    card = enrich_pulse_fields(card, client=None)
    card.holder_position = {
        "in_favorites": True,
        "in_portfolio": False,
        "paper": name,
        "ticker": ticker,
        "last_price": card.last_price,
        "position_source": "mcp",
    }
    card.position_text = f"В Избранном: {name}. Позиции нет — суммы не показываем."
    card.for_you = (
        f"{name} ({ticker}) есть в Избранном. Позиции нет — суммы не показываем. "
        f"{quote} Это разбор факта, не рекомендация сделки."
    )
    card.for_you_source = "rules"
    card.level = level
    card.verified = True
    card.explain = explain
    # Ссылки из explain — на видном месте, не только «заявка».
    card.post_links = list(explain.get("links") or []) + [
        L for L in (card.post_links or [])
        if L.get("url") and L.get("url") not in {x.get("url") for x in (explain.get("links") or [])}
    ]
    if card.agent_assessment is not None:
        if explain.get("cause_kind") == "dividend_gap":
            div = dividend
            last_buy = _day(div.last_buy_date) if div else ""
            record = _day(div.record_date) if div else ""
            payment = _day(div.payment_date) if div else ""
            card.agent_assessment["summary"] = (
                "Следующий шаг после факта цены — проверить дивидендный календарь и страницу бумаги, не сделку."
            )
            card.agent_assessment["first_step"] = (
                "Проверьте, были ли акции на дату last buy"
                + (f" ({format_ru_datetime(last_buy)})" if last_buy else "")
                + " и фиксации реестра"
                + (f" ({format_ru_datetime(record)})" if record else "")
                + "."
            )
            card.agent_assessment["next_step"] = (
                "Откройте бумагу (кнопка ниже), сверьте дату выплаты"
                + (f" ({format_ru_datetime(payment)})" if payment else "")
                + " и при необходимости нажмите «Спросить AI об этом». Без рекомендации сделки."
            )
            card.agent_assessment["watchlist"] = (
                "Дата выплаты дивиденда и новые сообщения эмитента."
            )
            card.agent_assessment["scenarios"] = [
                "Сначала снять неопределённость: были ли акции на last buy / реестр.",
                "Затем сверить дату выплаты и страницу бумаги в Т‑Инвестициях.",
                "Под наблюдением: выплата и новые сообщения эмитента — без рекомендации сделки.",
            ]
        else:
            card.agent_assessment["summary"] = (
                "Следующий шаг после факта цены — страница бумаги и источник движения, не сделка."
            )
            card.agent_assessment["first_step"] = (
                "Откройте страницу бумаги и проверьте, нет ли свежей новости или сообщения эмитента."
            )
            card.agent_assessment["next_step"] = (
                explain.get("next_step")
                or "Сверьте цену на странице бумаги; детали — через «Спросить AI об этом»."
            )
            card.agent_assessment["watchlist"] = (
                "Повторные сильные ходы цены и новые сообщения по эмитенту."
            )
    return card


def resolve_share(client: SandboxClient, ticker: str, market: str = "share"):
    hits = client.find_instruments(ticker, bonds_only=False)
    want = ticker.upper()
    needle = "CURRENCY" if market == "fx" else "SHARE"
    for hit in hits:
        if (hit.ticker or "").upper() == want and needle in (hit.instrument_type or "").upper():
            return hit
    for hit in hits:
        if (hit.ticker or "").upper() == want:
            return hit
    return None


def _telegram_ready(env: dict) -> bool:
    return bool((env.get("TELEGRAM_BOT_TOKEN") or "").strip() and (env.get("TELEGRAM_CHAT_ID") or "").strip())


def notify_share(env: dict, store, fingerprint: str, card: Card, *, market: str = "share") -> dict:
    name = card.instrument_name or card.ticker or "акция"
    ticker = card.ticker or name
    day_key = share_day_notice_key(ticker, card.source_date or "", market=market)
    url = card_open_url(
        (env.get("PUBLIC_BASE_URL") or "https://t-invest-radar.duckdns.org").rstrip("/"),
        ticker,
    )
    if store.notice_sent(fingerprint, "telegram") or store.notice_sent(day_key, "telegram"):
        return {"paper": name, "ok": False, "skipped": "уже отправлено", "open_url": url}
    if not _telegram_ready(env):
        return {
            "paper": name,
            "ok": False,
            "skipped": "нет TELEGRAM_BOT_TOKEN или TELEGRAM_CHAT_ID",
            "open_url": url,
        }
    text = push_text(name, card.headline or "движение цены", card.quote or "")
    result = send_telegram(env, text, button_url=url)
    if result.get("ok"):
        store.mark_notice(fingerprint, "telegram")
        store.mark_notice(day_key, "telegram")
    result["paper"] = name
    result["open_url"] = url
    return result


def scan_shares(client: SandboxClient, port: dict, store, env: dict) -> dict[str, Any]:
    """Акции (±3%) и валюты (±1%) из избранного. Тише порога в ленту не пишем."""
    checked = 0
    alerts: list[Card] = []
    notes: list[dict[str, Any]] = []
    telegram: list[dict] = []
    errors: list[str] = []
    for row, market in favorite_markets(port):
        ticker = str(row.get("ticker") or "")
        name = str(row.get("name") or ticker)
        try:
            hit = resolve_share(client, ticker, market)
        except Exception as exc:
            errors.append(f"{ticker}: {exc}")
            continue
        if hit is None:
            errors.append(f"{ticker}: инструмент не найден")
            continue
        instrument_id = hit.uid or hit.figi
        if not instrument_id:
            errors.append(f"{ticker}: нет uid")
            continue
        try:
            candles = client.get_daily_candles(instrument_id, days=15)
        except Exception as exc:
            errors.append(f"{ticker}: {exc}")
            continue
        if len(candles) < 2:
            errors.append(f"{ticker}: мало свечей")
            continue
        day, last = candles[-1]
        prev_day, prev = candles[-2]
        checked += 1
        pct = rounded_move(prev, last)
        level = price_level(pct, market)
        fp = share_fingerprint(ticker, day, pct, market=market)
        day_key = share_day_notice_key(ticker, day, market=market)
        seen_id = f"{market}:{ticker}"
        previous = store.get_seen(seen_id)
        prev_fp = None if previous is None else previous.get("fingerprint")
        # Старый формат с точным pct и новый day|direction — оба считаем тем же днём.
        same_day = bool(prev_fp) and (
            prev_fp == fp
            or prev_fp.startswith(f"{market}|{ticker.upper()}|{day}|")
            or prev_fp.startswith(f"share|{ticker.upper()}|{day}|")
        )
        if not prev_fp:
            outcome = "baseline"
        elif same_day:
            outcome = "nothing_new"
        else:
            outcome = "new"
        store.upsert_seen(seen_id, name, fp, "alert" if level else "quiet")
        if level is None or not share_day_fresh(parse_day(day)):
            continue
        dividends: list[ShareDividend] = []
        if market == "share":
            try:
                dividends = client.get_dividends(
                    figi=hit.figi or "",
                    instrument_id=instrument_id,
                    days_back=45,
                    days_forward=45,
                )
            except Exception as exc:
                errors.append(f"{ticker}: dividends {exc}")
        card = build_share_card(
            name=hit.name or name,
            ticker=hit.ticker or ticker,
            instrument_id=instrument_id,
            day=day,
            prev=prev,
            last=last,
            pct=pct,
            market=market,
            prev_day=prev_day,
            dividends=dividends,
        )
        if card is None:
            continue
        alerts.append(card)
        notes.append({
            "ticker": card.ticker,
            "name": card.instrument_name,
            "pct": pct,
            "level": level,
            "day": day,
            "market": market,
            "outcome": outcome,
        })
        if outcome == "nothing_new" or store.notice_sent(fp, "telegram") or store.notice_sent(day_key, "telegram"):
            notes[-1]["telegram"] = "skip_duplicate"
            continue
        telegram.append(notify_share(env, store, fp, card, market=market))
    return {
        "checked": checked,
        "crossed": len(alerts),
        "alerts": alerts,
        "notes": notes,
        "telegram": telegram,
        "errors": errors,
    }


def merge_share_cards(alert_cards: list[Card], cards_path: Path, meta_path: Path, stats: dict) -> None:
    existing: list[dict] = []
    if cards_path.is_file():
        loaded = json.loads(cards_path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            existing = loaded
    kept = [
        row for row in existing
        if not str(row.get("source_url") or "").startswith("tinvest://candle/")
        and row.get("event_type") != "price_move"
    ]
    payload = [*kept, *[asdict(card) for card in alert_cards]]
    payload.sort(key=lambda row: (
        0 if row.get("level") == "red" else 1 if row.get("level") == "yellow" else 2,
        str(row.get("ticker") or ""),
    ))
    cards_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    meta: dict = {}
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            meta = {}
    from datetime import datetime, timezone
    meta.update({
        "built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "shares_monitored": stats.get("checked"),
        "shares_source": "REST MarketDataService/GetCandles CANDLE_INTERVAL_DAY",
        "shares_threshold_pct": 3,
        "shares_crossed": stats.get("crossed"),
        "share_alerts": stats.get("notes") or [],
        "shares_note": "Акции из избранного. Сигнал — два последних дневных закрытия T-Invest, не центр раскрытия.",
    })
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
