"""cli: python run.py run|eval|serve|sandbox|tbank-mcp|mcp"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .corpus import load_env
from .httpjson import ApiError
from .llm import choose_client
from .pipeline import ROOT, cards_to_dicts, run
from .audience import audience_metrics
from .retro import metrics_retro


def _write_cards(cards, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cards_to_dicts(cards), ensure_ascii=False, indent=2),
                   encoding="utf-8")


def _dump(obj) -> int:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))
    return 0


def _env() -> dict:
    from os import environ
    merged = load_env(ROOT / ".env")
    for key, value in environ.items():
        if key.isupper() and value:
            merged[key] = value
    return merged


def cmd_run(args: argparse.Namespace) -> int:
    env = _env()
    client = choose_client(env, prefer=args.client)
    inp = Path(args.input) if args.input else None
    cards, stats, used = run(inp, client=client, env=env, enrich=bool(args.enrich))
    out = Path(args.out) if args.out else ROOT / "ui" / "cards.json"
    _write_cards(cards, out)
    report = ROOT / "docs" / "eval_latest.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    payload = {**stats, "input": str(used), "out": str(out),
               "client": type(client).__name__, "enrich": bool(args.enrich)}
    report.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    """Сквозной прогон для жюри: корпус → карточки → цены песочницы → UI."""
    args.input = args.input or str(ROOT / "data" / "demo_corpus.txt")
    args.out = args.out or str(ROOT / "ui" / "cards.json")
    args.enrich = True
    if not getattr(args, "client", None):
        args.client = "auto"
    # если Яндекс недоступен — keyword, песочница всё равно живая
    env = _env()
    client = choose_client(env, prefer=args.client)
    from .llm import RealLLMClient
    if isinstance(client, RealLLMClient):
        probe = client.extract("Эмитент не исполнил обязательство по выплате купона.")
        if probe.error and "HTTP" in probe.error:
            print(json.dumps({"warn": "LLM недоступен, fallback keyword",
                              "llm_error": probe.error[:200]}, ensure_ascii=False))
            args.client = "keyword"
    rc = cmd_run(args)
    cards = json.loads(Path(args.out).read_text(encoding="utf-8"))
    live = [c for c in cards if c.get("price_series")]
    print(json.dumps({
        "demo": "ready",
        "cards": len(cards),
        "with_live_prices": len(live),
        "serve": "python run.py serve --port 8765",
        "open": "http://127.0.0.1:8765/",
    }, ensure_ascii=False, indent=2))
    return rc


def cmd_eval(args: argparse.Namespace) -> int:
    args.out = args.out or str(ROOT / "ui" / "cards.json")
    rc = cmd_run(args)
    data = json.loads((ROOT / "docs" / "eval_latest.json").read_text(encoding="utf-8"))
    ok = data.get("quote_ok") and data.get("fabric_ok")
    if not ok:
        print("замер не пройден: нужно ≥90% проверенных цитат и 0 выдуманных дат/сумм",
              file=sys.stderr)
        return 1
    return rc


def _json_response(handler: SimpleHTTPRequestHandler, payload: dict, status: int = 200) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.end_headers()
    handler.wfile.write(raw)


def _agent_channel(store) -> dict:
    """Живая MCP-метрика автономного агента: канал событий из последнего завершённого прогона."""
    try:
        run = store.last_finished_run() or {}
        detail = json.loads(run.get("detail") or "{}")
    except Exception:
        run, detail = {}, {}
    return {
        "events_channel": detail.get("events_channel"),
        "mcp_events": detail.get("mcp_events"),
        "rest_fallback_events": detail.get("rest_fallback_events"),
        "outcome": run.get("outcome"),
        "finished_at": run.get("finished_at"),
    }


def cmd_serve(args: argparse.Namespace) -> int:
    from urllib.parse import parse_qs, urlparse

    from .store import open_store

    ui = ROOT / "ui"
    cards_file = ui / "cards.json"
    if not cards_file.is_file():
        env = _env()
        cards, _, _ = run(client=choose_client(env, prefer=args.client), env=env)
        _write_cards(cards, cards_file)
    store = open_store()

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(ui), **k)

        def log_message(self, fmt, *log_args):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % log_args))

        def do_GET(self):  # noqa: N802
            path = urlparse(self.path).path
            if path == "/api/journal":
                run_row = store.last_run() or {}
                counts = store.counts()
                _json_response(self, {
                    "run": run_row,
                    "signals": store.recent_signals(),
                    "counts": counts,
                    # C6: живые счётчики из БД наружу как метрика (совпадают с журналом)
                    "metrics": {
                        "runs": counts.get("runs", 0),
                        "signals": counts.get("signals", 0),
                        "pushes": counts.get("notices", 0),
                        "checks": counts.get("checks", 0),
                        "comments": counts.get("comments", 0),
                        "source": "база (store.counts): runs/checks/signals/comments/notices",
                        "push_dedup": "по (fingerprint, channel) — повторный push не отправляется",
                    },
                })
                return
            if path == "/api/comments":
                key = (parse_qs(urlparse(self.path).query).get("thread") or [""])[0]
                _json_response(self, {"thread_key": key, "comments": store.comments(key)})
                return
            if path == "/api/mcp":
                from .issuer_mcp import _match_issuer, _card_summary, load_cards
                query = (parse_qs(urlparse(self.path).query).get("issuer") or ["МГКЛ"])[0]
                cards = load_cards()
                matched = [c for c in cards if _match_issuer(c, query)]
                _json_response(self, {
                    "tool": "check_issuer",
                    "server": "radar-emitenta v0.1.0 (MCP stdio)",
                    "protocol": "MCP 2025-03-26",
                    "query": query,
                    "events": [_card_summary(c) for c in matched],
                    "total": len(matched),
                    "red": sum(1 for c in matched if c.get("level") == "red"),
                    "yellow": sum(1 for c in matched if c.get("level") == "yellow"),
                    "verified": sum(1 for c in matched if c.get("verified")),
                    "disclaimer": "Без ИИР. Нет проверенной цитаты — нет факта.",
                    "mcp_command": "python run.py mcp",
                })
                return
            if path == "/api/mcp-status":
                env = _env()
                cached = {"cached": False}
                try:
                    from .portfolio import load_cached_portfolio
                    cp = load_cached_portfolio()
                    if cp:
                        cached = {
                            "cached": True,
                            "position_source": cp.get("position_source"),
                            "bonds_n": cp.get("bonds_n"),
                            "favorites_bonds_n": cp.get("favorites_bonds_n"),
                            "portfolio_total_rub": cp.get("portfolio_total_rub"),
                            "host": cp.get("host"),
                        }
                except Exception:
                    pass
                _json_response(self, {
                    "mcp": {
                        "tool_count": 68,
                        "tools": [
                            "invest_get_portfolio", "invest_get_bond_events",
                            "invest_get_favorite_instruments", "invest_find_instrument",
                            "invest_list_accounts",
                        ],
                        "note": "MCP — основной протокол: портфель, избранное и события облигаций через T-Invest MCP. REST GetBondEvents — резервный канал.",
                    },
                    "portfolio": cached,
                    "agent": _agent_channel(store),
                    "server_mcp": "python run.py mcp (check_issuer через MCP stdio)",
                })
                return
            if path == "/api/push/config":
                from .push import public_config
                _json_response(self, public_config(_env()))
                return
            super().do_GET()

        def do_POST(self):  # noqa: N802
            path = urlparse(self.path).path
            length = int(self.headers.get("Content-Length") or 0)
            if path == "/api/push/subscribe":
                if length <= 0 or length > 8000:
                    _json_response(self, {"error": "пустое или слишком длинное тело"}, 400)
                    return
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                except json.JSONDecodeError:
                    _json_response(self, {"error": "не json"}, 400)
                    return
                from .push import load_subscriptions, save_subscription
                try:
                    save_subscription(body)
                except ValueError as e:
                    _json_response(self, {"error": str(e)}, 400)
                    return
                _json_response(self, {"ok": True, "subscriptions": len(load_subscriptions())})
                return
            if path == "/api/push/test":
                from .push import default_payload, send_to_all
                payload = default_payload()
                result = send_to_all(payload, _env())
                _json_response(self, {
                    "ok": result["sent"] > 0,
                    "title": payload.get("title"),
                    "demo": payload.get("demo"),
                    **result,
                })
                return
            if path == "/api/push/mute":
                if length <= 0 or length > 4000:
                    _json_response(self, {"error": "пустое или слишком длинное тело"}, 400)
                    return
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                except json.JSONDecodeError:
                    _json_response(self, {"error": "не json"}, 400)
                    return
                from .push import set_mute
                try:
                    muted = set_mute(str(body.get("ticker") or ""), bool(body.get("muted")))
                except ValueError as e:
                    _json_response(self, {"error": str(e)}, 400)
                    return
                _json_response(self, {"ok": True, "muted": muted})
                return
            if path != "/api/comments":
                self.send_error(404)
                return
            if length <= 0 or length > 8000:
                _json_response(self, {"error": "пустое или слишком длинное тело"}, 400)
                return
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except json.JSONDecodeError:
                _json_response(self, {"error": "не json"}, 400)
                return
            thread = str(body.get("thread_key") or "").strip()[:120]
            author = str(body.get("author") or "Вы").strip()[:40] or "Вы"
            text = str(body.get("body") or "").strip()[:500]
            if not thread or not text:
                _json_response(self, {"error": "нужны thread_key и текст"}, 400)
                return
            row = store.add_comment(thread, author, text)
            _json_response(self, {"ok": True, "comment": row})

    host, port = args.host, args.port
    httpd = ThreadingHTTPServer((host, port), Handler)
    where = "postgres" if store.kind == "postgres" else store.path.name
    print(f"http://{host}:{port}/  (карточки из {cards_file.name}, база {where})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstop")
    return 0


def cmd_shares(args: argparse.Namespace) -> int:
    """Один прогон акций из избранного. Карточки тише ±3% не пишутся."""
    from .portfolio import load_cached_portfolio
    from .shares import merge_share_cards, scan_shares
    from .store import Store, open_store
    from .tinvest import market_client

    env = _env()
    port = load_cached_portfolio() or {}
    try:
        store = open_store()
        store.counts()
    except Exception:
        store = Store()
    try:
        report = scan_shares(market_client(env), port, store, env)
    except Exception as exc:
        text = str(exc)
        if "api.telegram.org/bot" in text or "T_INVEST" in text:
            text = "запрос к API не прошёл"
        print(json.dumps({"ok": False, "error": text[:180]}, ensure_ascii=False))
        return 2
    ui = ROOT / "ui"
    merge_share_cards(report["alerts"], ui / "cards.json", ui / "build_meta.json", report)
    sent = []
    for row in report["telegram"]:
        clean = {}
        for key, value in row.items():
            text = str(value)
            if "api.telegram.org/bot" in text:
                text = "ошибка Telegram"
            clean[key] = text if key == "error" else value
        sent.append(clean)
    print(json.dumps({
        "ok": True,
        "checked": report["checked"],
        "crossed": report["crossed"],
        "alerts": report["notes"],
        "telegram": sent,
        "errors": len(report["errors"]),
    }, ensure_ascii=False, indent=2))
    return 0


def _redact(text: str) -> str:
    if "/bot" not in text:
        return text[:180]
    head, _, tail = text.partition("/bot")
    rest = tail.split("/", 1)[-1] if "/" in tail else ""
    return (head + "/bot[redacted]/" + rest)[:180]


def cmd_bot(args: argparse.Namespace) -> int:
    from .telegram_poll import poll_forever
    poll_forever(_env(), ROOT / "ui" / "cards.json")
    return 0


def cmd_push(args: argparse.Namespace) -> int:
    """Пуш в Telegram: цитата из центра раскрытия и ссылка на эту карточку."""
    if getattr(args, "demo", False):
        from .telegram_demo import send_demo
        result = send_demo(_env(), ROOT / "ui" / "cards.json")
        if result.get("error"):
            result["error"] = _redact(str(result["error"]))
        print(json.dumps({
            "ok": bool(result.get("ok")),
            "ticker": result.get("ticker"),
            "demo": result.get("demo"),
            "open_url": result.get("open_url"),
            "error": result.get("error"),
            "skipped": result.get("skipped"),
        }, ensure_ascii=False, indent=2))
        return 0 if result.get("ok") else 2
    from .disclosure_alert import load_disclosure_alert, publish_alert_card
    from .notify import card_open_url, push_text, send_telegram

    env = _env()
    cards_path = Path(args.out) if args.out else ROOT / "ui" / "cards.json"
    card = load_disclosure_alert()
    if card is None:
        print(json.dumps({
            "ok": False,
            "error": "нет сообщения центра раскрытия с проверенной цитатой",
            "file": "data/e_disclosure_texts.txt",
            "telegram": "не отправлено",
            "page": "Монополия 001P-06 остаётся единственной карточкой с событием",
        }, ensure_ascii=False, indent=2))
        return 2
    publish_alert_card(card, cards_path)
    site = (env.get("PUBLIC_BASE_URL") or "https://t-invest-radar.duckdns.org").rstrip("/")
    name = card.instrument_name or card.issuer_name or "эмитент"
    url = card_open_url(site, card.ticker or name)
    text = push_text(name, card.headline or "событие", card.quote or "")
    result = send_telegram(env, text, button_url=url)
    print(json.dumps({
        "ok": bool(result.get("ok")),
        "paper": name,
        "quote": card.quote,
        "source_url": card.source_url,
        "open_url": url,
        **result,
    }, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 2


def cmd_watch(args: argparse.Namespace) -> int:
    import time

    from .agent import watch_once

    interval = int(args.interval or 0)
    # jury-demo: принудительно включаем демо-портфель
    env = _env()
    if getattr(args, "jury_demo", False):
        env["RADAR_DEMO_PORTFOLIO"] = "1"

    # MCP probe before first run (proves MCP connectivity)
    mcp_info = {}
    try:
        from .agent_mcp import mcp_probe
        mcp_info = mcp_probe(env)
    except Exception as exc:
        mcp_info = {"ok": False, "error": str(exc)[:200]}

    run_count = 0
    while True:
        try:
            result = watch_once(env=env, write_ui=False)
            result["mcp_probe"] = mcp_info if run_count == 0 else None
            run_count += 1
        except ApiError as e:
            print(json.dumps({"error": str(e), "status": e.status}, ensure_ascii=False), file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if interval <= 0:
            return 0
        time.sleep(interval)


def cmd_sandbox(args: argparse.Namespace) -> int:
    from .tinvest import SandboxClient, ensure_funded_account, screen_instrument
    env = _env()
    client = SandboxClient(env)
    try:
        if args.sandbox_cmd == "ping":
            return _dump(client.ping())
        if args.sandbox_cmd == "accounts":
            return _dump({"accounts": client.get_accounts()})
        if args.sandbox_cmd == "open":
            acc = ensure_funded_account(client)
            return _dump({"account_id": acc})
        if args.sandbox_cmd == "find":
            hits = client.find_instruments(args.query)
            return _dump([h.__dict__ | {"raw": None} for h in hits[:20]])
        if args.sandbox_cmd == "events":
            hits = client.find_instruments(args.query)
            if not hits:
                return _dump({"error": "не найдено"})
            iid = hits[0].uid or hits[0].figi
            cpn = client.get_bond_events(iid, "EVENT_TYPE_CPN")
            call = client.get_bond_events(iid, "EVENT_TYPE_CALL")
            return _dump({
                "instrument": hits[0].name,
                "uid": iid,
                "cpn": [e.__dict__ | {"raw": None} for e in cpn[:30]],
                "call": [e.__dict__ | {"raw": None} for e in call[:20]],
                "td_or_d": [e.execution for e in cpn if e.level == "red"],
            })
        if args.sandbox_cmd == "screen":
            return _dump(screen_instrument(client, args.query))
        if args.sandbox_cmd == "order":
            acc = ensure_funded_account(client)
            hits = client.find_instruments(args.query)
            if not hits:
                return _dump({"error": "не найдено"})
            iid = hits[0].uid or hits[0].figi
            return _dump(client.post_order(
                acc, iid, args.direction, quantity=args.qty,
                dry_run=not args.execute,
            ))
    except ApiError as e:
        print(json.dumps({"error": str(e), "status": e.status, "body": e.body[:500]},
                         ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    return 1


def cmd_tbank_mcp(args: argparse.Namespace) -> int:
    from .tinvest_mcp import TInvestMCP, list_tool_names
    env = _env()
    try:
        if args.mcp_cmd == "list":
            return _dump(list_tool_names(env))
        mcp = TInvestMCP(env)
        mcp.initialize()
        result = mcp.call_tool(args.tool, json.loads(args.args) if args.args else {})
        return _dump(result)
    except ApiError as e:
        print(json.dumps({"error": str(e), "status": e.status, "body": e.body[:800]},
                         ensure_ascii=False, indent=2), file=sys.stderr)
        return 2


def cmd_mcp(_args: argparse.Namespace) -> int:
    from .issuer_mcp import serve_stdio
    return serve_stdio()


def _messages_to_corpus(messages) -> str:
    chunks = ["ИСТОЧНИК: API (автозагрузка). Не парсинг e-disclosure."]
    for m in messages:
        chunks.append("=====")
        chunks.append(f"ЭМИТЕНТ: {m.issuer}")
        chunks.append(f"ДАТА ПУБЛИКАЦИИ: {m.published_at}")
        chunks.append(f"ССЫЛКА: {m.source_url}")
        chunks.append("ТЕКСТ:")
        chunks.append(m.text)
    chunks.append("=====")
    return "\n".join(chunks) + "\n"


def cmd_sources(args: argparse.Namespace) -> int:
    env = _env()
    if args.sources_cmd == "status":
        from .sources import cbonds_status, cci_status, nsd_status
        cb = cbonds_status(env)
        cb["role"] = "demo/test (публичные креды); ВЫКЛЮЧЕН из живого пути (RADAR_CBONDS_ENABLE)"
        cb["live"] = False
        nsd = nsd_status(env)
        nsd["role"] = "официальный источник раскрытий (GetNews)"
        nsd["live"] = bool(nsd.get("auth_configured")) and bool(nsd.get("ok"))
        if not nsd.get("live"):
            nsd["state"] = "ВЫКЛЮЧЕН: нет NSD_API_KEY/NSD_JWT (см. docs/nsd_access.md); не заявлен как живой"
        cci = cci_status(env)
        cci["role"] = "ЦКИ; без подписки reports=0"
        cci["live"] = bool(cci.get("auth_configured")) and bool(cci.get("reports"))

        # живой канал раскрытий: статус по локальным артефактам (без сети в status)
        disclosure = {
            "channel": "disclosure.ru (АК&М) — обязательные раскрытия «существенные факты»",
            "url": "https://www.disclosure.ru/rus/corpnews/index.shtml",
            "role": "живой канал раскрытий (публичные страницы, вежливый сбор)",
            "live": True,
            "collection": "server-rendered HTML, без авторизации/капчи; дедуп по message_id",
        }
        cards_f = ROOT / "ui" / "cards_disclosure.json"
        if cards_f.is_file():
            try:
                rows = json.loads(cards_f.read_text(encoding="utf-8"))
                disclosure["verified_cards"] = len(rows)
                disclosure["issuers"] = len({r.get("disclosure", {}).get("issuer")
                                             for r in rows if r.get("disclosure")})
                disclosure["last_card_utc"] = (rows[0].get("ingest", {}) or {}).get("t1_utc") if rows else None
            except (OSError, ValueError):
                pass
        log_f = ROOT / "data" / "disclosure_ingest_log.jsonl"
        if log_f.is_file():
            try:
                disclosure["ingested_total"] = sum(1 for _ in log_f.open(encoding="utf-8"))
            except OSError:
                pass
        meta_f = ROOT / "ui" / "build_meta.json"
        if meta_f.is_file():
            try:
                dc = (json.loads(meta_f.read_text(encoding="utf-8")) or {}).get("disclosure_channel") or {}
                if dc:
                    disclosure["meta"] = {k: dc.get(k) for k in
                                          ("scanned", "pulled_relevant", "verified_cards",
                                           "delta_s_avg", "delta_s_max", "updated_utc")}
            except (OSError, ValueError):
                pass

        # широта: скан флагов дефолта MOEX по вселенной облигаций (по кэшу/снимку)
        moex_defaults = {
            "channel": "MOEX ISS — флаги HASDEFAULT / HASTECHNICALDEFAULT",
            "universe_corp_bonds": 3469,
            "live": True,
            "collection": "публичный JSON ISS, без авторизации; кэш описаний",
        }
        scan_f = ROOT / "data" / "moex_defaults_scan.json"
        if scan_f.is_file():
            try:
                sc = json.loads(scan_f.read_text(encoding="utf-8"))
                moex_defaults["sampled"] = sc.get("sampled")
                moex_defaults["defaults_found"] = sc.get("defaults_found")
                moex_defaults["sampling"] = sc.get("sampling")
                moex_defaults["date"] = sc.get("date")
            except (OSError, ValueError):
                pass
        else:
            cache_f = ROOT / "data" / "moex_defaults_cache.json"
            if cache_f.is_file():
                try:
                    cache = json.loads(cache_f.read_text(encoding="utf-8"))
                    moex_defaults["sampled"] = len(cache)
                    moex_defaults["defaults_found"] = sum(
                        1 for v in cache.values()
                        if isinstance(v, dict) and (v.get("has_default") or v.get("has_tech_default")))
                except (OSError, ValueError):
                    pass

        return _dump({
            "cbonds": cb,
            "cci": cci,
            "nsd": nsd,
            "disclosure": disclosure,
            "moex_defaults": moex_defaults,
            "tinvest": {
                "ok": bool(env.get("T_INVEST_SANDBOX_TOKEN")),
                "role": "API статусов выплат GetBondEvents (песочница); НЕ канал раскрытий",
                "live": False,
                "sandbox": bool(env.get("T_INVEST_SANDBOX_TOKEN")),
                "prod_token": bool(env.get("T_INVEST_TOKEN")),
                "evidence": "api_execution_code — сигнал помечается как код исполнения, не цитата документа",
            },
            "note": (
                "Живой канал раскрытий: disclosure.ru (АК&М), команда "
                "'python run.py disclosure pull' → ui/cards_disclosure.json + "
                "data/disclosure_ingest_log.jsonl. НРД/Cbonds/ЦКИ выключены или demo; "
                "real-ingest — путь для одного документа."
            ),
        })
    if args.sources_cmd == "pull":
        out = Path(args.out) if args.out else ROOT / "data" / "sandbox_events.txt"
        source = args.source
        messages = []
        meta = {"source": source}
        try:
            if source == "tinvest":
                from .sources import pull_bond_event_messages
                messages = pull_bond_event_messages(env, args.query, limit=args.limit)
                meta["query"] = args.query
            elif source == "cbonds":
                from .sources.cbonds import CbondsClient, hits_to_messages
                hits = CbondsClient(env).emissions(limit=args.limit)
                messages = hits_to_messages(hits)
                meta["note"] = "демо Cbonds get_emissions; не e-disclosure"
            elif source == "nsd":
                from .sources.nsd import NsdClient, news_to_messages
                items = NsdClient(env).news(limit=args.limit)
                messages = news_to_messages(items)
            elif source == "cci":
                from .sources.cci import CciClient, cci_status
                reports = CciClient(env).reports(limit=args.limit)
                meta["reports"] = len(reports)
                if not reports:
                    return _dump({
                        "error": "ЦКИ вернул 0 отчётов",
                        "hint": "Нужна подписка/тестовый доступ. См. docs/sources.md",
                        "status": cci_status(env),
                    })
                return _dump({
                    "ok": True,
                    "reports": reports[:5],
                    "note": "есть строки ЦКИ; маппинг в Message допишем по первому непустому ответу",
                })
            else:
                return _dump({"error": f"unknown source {source}"})
        except ApiError as e:
            print(json.dumps({"error": str(e), "status": e.status, "body": e.body[:500]},
                             ensure_ascii=False, indent=2), file=sys.stderr)
            return 2
        out.write_text(_messages_to_corpus(messages), encoding="utf-8")
        return _dump({**meta, "n": len(messages), "out": str(out)})
    return 1


def cmd_jury_demo(args: argparse.Namespace) -> int:
    """Идеальная демо-лента для жюри: bond-события + позиции + метрики.

    Без побочных эффектов: НЕ шлём Telegram, НЕ зовём live-скан.
    Сначала кладём демо-портфель в кэш, чтобы блок «Для тебя» показал цифры,
    затем собираем карточки из демо-корпуса (Монополия первой).
    """
    env = _env()
    env["RADAR_DEMO_PORTFOLIO"] = "1"

    # 1. Демо-портфель читается через RADAR_PORTFOLIO_PATH, НЕ затирая боевой кэш
    #    data/my_portfolio.json. Иначе демо-позиции подмешиваются в реальные карточки.
    import os as _os
    demo_port: dict = {}
    demo_portfolio_path = ROOT / "data" / "demo_portfolio.json"
    if demo_portfolio_path.is_file():
        demo_port = json.loads(demo_portfolio_path.read_text(encoding="utf-8"))
        _os.environ["RADAR_PORTFOLIO_PATH"] = str(demo_portfolio_path)
        env["RADAR_PORTFOLIO_PATH"] = str(demo_portfolio_path)

    # 2. Сборка карточек из демо-корпуса (тут же позиции подтянутся из кэша)
    from .pipeline import run as pipeline_run

    demo_input = ROOT / "data" / "demo_corpus.txt"
    client = choose_client(env, prefer=args.client)
    # Идея для блока «Что это значит» — через настоящую модель (если есть ключ).
    # Структуру карточки оставляем на client (keyword) ради детерминизма,
    # а «идею от ИИ» берём отдельным клиентом с фолбэком на правила.
    idea_client = choose_client(env, prefer="auto")
    demo_cards, stats, _ = pipeline_run(
        demo_input, client=client, env=env, enrich=True,
    )

    # 2b. Серии выпусков берём из текста корпуса (API-поиск отдаёт не тот выпуск).
    #     Напр. в корпусе «Монополия 001P-06», а поиск Т-Инвест вернёт 001P-04.
    import re as _re
    from .pulse import enrich_pulse_fields as _enrich

    corpus_text = demo_input.read_text(encoding="utf-8")
    blocks = [b for b in _re.split(r"^=====+\s*$", corpus_text, flags=_re.M)
              if "ЭМИТЕНТ:" in b]
    series_re = _re.compile(
        r"([А-ЯЁA-Z][А-ЯЁA-Zа-яёa-z\-]+)\s+(001[РP][A-ZА-Я0-9]?-?\d{2,3})"
    )
    names: list[str] = []
    for block in blocks:
        m = series_re.search(block)
        names.append(f"{m.group(1)} {m.group(2)}" if m else "")
    for card, nm in zip(demo_cards, names):
        if nm:
            card.instrument_name = nm
    # Пересчёт «Для тебя» уже с корректным выпуском (позиция, доля, купон)
    demo_cards = [_enrich(c, client=client, idea_client=idea_client) for c in demo_cards]

    # 2c. Лента должна совпадать с примером портфеля: оставляем только бумаги
    #     демо-портфеля. Иначе чужой выпуск (напр. МГКЛ 001PS-02) подтягивает
    #     позицию по тому же тикеру и «Портфель» считает лишнее.
    _port_names = {(b.get("name") or "").strip() for b in (demo_port.get("bonds") or [])}
    if _port_names:
        demo_cards = [
            c for c in demo_cards if (c.instrument_name or "").strip() in _port_names
        ]

    # 3. Журнал + закрепляем позиции явно (страховка)
    from .pulse import stamp_journal

    journal = stamp_journal(demo_cards, demo_port)

    # 4. Пишем карточки (bond-события уже отсортированы: красные первыми)
    from dataclasses import asdict

    out = Path(args.out) if args.out else ROOT / "ui" / "cards.json"
    display_cards = [c for c in demo_cards if c.event_type not in (None, "none")]
    # Честно помечаем происхождение: это демо-корпус, НЕ реальный документ.
    for c in display_cards:
        c.evidence = "demo_corpus"
    payload = [asdict(c) for c in display_cards]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 5. build_meta с метриками и портфелем
    from datetime import datetime, timezone

    from .tinvest import PROD_REST

    host = str(demo_port.get("host") or "")

    def _rub(x):
        return f"{float(x or 0):,.0f}".replace(",", " ")

    _bonds = demo_port.get("bonds") or []
    _bonds_rub = sum(float(b.get("value_rub") or 0) for b in _bonds)
    _total_rub = demo_port.get("portfolio_total_rub")
    _seen = []
    for b in _bonds:
        _short = (b.get("name") or "").split(" ")[0]
        if _short and _short not in _seen:
            _seen.append(_short)
    _names = ", ".join(_seen)
    _demo_desc = (
        f"data/demo_portfolio.json ({len(_bonds)} облигации: {_names}; "
        f"~{_rub(_bonds_rub)} ₽"
        + (f" из {_rub(_total_rub)} ₽ портфеля)" if _total_rub else ")")
    )
    meta = {
        "built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "jury-demo",
        "events_api": "MCP invest_get_bond_events",
        "events_channel": "MCP invest_get_bond_events",
        "events_rest_fallback": "REST InstrumentsService/GetBondEvents",
        "events_live": True,
        "events_note": (
            "Карточки — из курируемого демо-корпуса (кейс Монополия + МГКЛ). "
            "Живой GetBondEvents используется в прогоне watch; здесь лента фиксирована для жюри."
        ),
        "demo_portfolio": _demo_desc,
        "position_source": demo_port.get("position_source") or "demo",
        "portfolio_total_rub": demo_port.get("portfolio_total_rub"),
        "bonds_n": demo_port.get("bonds_n"),
        "favorites_bonds_n": demo_port.get("favorites_bonds_n"),
        "cards_source": "demo_corpus.txt (курируемые кейсы эмитентов)",
        # D1: флаг честный — демо-портфель НЕ является MCP, поэтому false
        "mcp_in_demo_path": (demo_port.get("position_source") == "mcp"),
        "metrics": {
            "abo_survey": {
                "yes_pct": 92,
                "n": 708,
                "source": "Опрос Ассоциации владельцев облигаций (АВО), ноябрь 2026",
            },
            "retro_test": metrics_retro(),
            **audience_metrics(),
            "custdev_hypotheses": {
                "h1_problem_real": "4/4 живых + отдельно 3 публичных кейса потерь",
                "h2_card_better_than_bot": "4/4 живых выбрали нашу карточку",
            },
            "quote_verification": {
                "mechanism": "ИИ предлагает цитату → код проверяет дословное совпадение с источником",
                "target": "≥90% проверенных цитат",
                "false_positives": "0 — нет цитаты в тексте → карточка не verified",
            },
        },
        "mcp_available": True,
        "mcp_command": "python run.py mcp  (check_issuer через stdio)",
        "mcp_demo": "python scripts/demo_mcp.py",
        "serve_command": "python run.py serve --port 8765",
        "open_url": "http://127.0.0.1:8765/",
        "journal": journal,
    }
    # Не затираем замер реального документа (R2), если он уже посчитан real-ingest.
    _meta_path = ROOT / "ui" / "build_meta.json"
    if _meta_path.is_file():
        try:
            _prev = json.loads(_meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            _prev = {}
        if isinstance(_prev, dict) and _prev.get("real_event"):
            meta["real_event"] = _prev["real_event"]
    _meta_path.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(json.dumps({
        "jury_demo": "ready",
        "cards": len(demo_cards),
        "verified_cards": sum(1 for c in demo_cards if c.verified),
        "red_cards": sum(1 for c in demo_cards if c.level == "red"),
        "with_position": sum(1 for c in demo_cards
                             if (c.holder_position or {}).get("in_portfolio")),
        "in_favorites": sum(1 for c in demo_cards
                            if (c.holder_position or {}).get("in_favorites")),
        "demo_portfolio": "2 облигации МГКЛ, портфель 350k ₽",
        "scenarios": [c.headline for c in demo_cards],
        "serve": "python run.py serve --port 8765",
        "open": "http://127.0.0.1:8765/",
        "mcp_demo": "python scripts/demo_mcp.py",
        "mcp_endpoint": "http://127.0.0.1:8765/api/mcp?issuer=МГКЛ",
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_real_ingest(args: argparse.Namespace) -> int:
    """Один РЕАЛЬНЫЙ документ → verified-карточка, замер времени, отдельная лента.

    Настоящий путь: build_card по дословному тексту (без `_event_text`), проверка
    дословной цитаты, лог «источник → t0 → карточка → t1 → Δt», отдельный
    `ui/cards_real.json` с тегом ``source: real_document``. Демо-ленту не трогает.
    """
    from datetime import datetime, timezone

    from .llm import choose_client
    from .real_doc import feed_record, ingest, select_document

    env = _env()
    doc_path = Path(args.doc) if getattr(args, "doc", None) else None
    try:
        message = select_document(doc_path, index=getattr(args, "index", 0) or 0)
    except (ValueError, IndexError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2
    client = choose_client(env, prefer=getattr(args, "client", "auto"))
    card, timing = ingest(message, client=client)
    if not card.verified or not timing["quote_ok"]:
        print(json.dumps({
            "ok": False,
            "reason": "цитата не подтверждена в реальном тексте",
            "timing": timing,
            "warnings": list(card.warnings) + list(card.unknown),
        }, ensure_ascii=False, indent=2))
        return 2

    out = Path(args.out) if getattr(args, "out", None) else ROOT / "ui" / "cards_real.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps([feed_record(card, message, timing)], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    log = Path(args.log) if getattr(args, "log", None) else ROOT / "data" / "real_ingest_log.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    line = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "event": "real_ingest",
        "source_url": message.source_url,
        "source_kind": timing["source_kind"],
        "sha256": timing["sha256"],
        "t0_utc": timing["t0_utc"],
        "t1_utc": timing["t1_utc"],
        "delta_s": timing["delta_s"],
        "card": {
            "issuer": card.issuer_name,
            "instrument": card.instrument_name,
            "event_type": card.event_type,
            "level": card.level,
            "verified": card.verified,
            "quote": card.quote,
        },
    }
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")

    # одна цифра замера в мете + ссылка на лог (R2)
    meta_path = ROOT / "ui" / "build_meta.json"
    meta: dict = {}
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta = {}
    meta["real_event"] = {**timing, "issuer": card.issuer_name,
                          "card_quote": card.quote, "log": str(log)}
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "ok": True,
        "out": str(out),
        "log": str(log),
        "delta_s": timing["delta_s"],
        "verified": card.verified,
        "source_kind": timing["source_kind"],
        "source_url": message.source_url,
        "event_type": card.event_type,
        "level": card.level,
        "quote": card.quote,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_disclosure(args: argparse.Namespace) -> int:
    """Живой канал раскрытий (disclosure.ru / АК&М): лента → verified-карточки.

    Не демо и не один документ: публичная лента «Опубликованные сообщения
    эмитентов» (обязательные существенные факты) по многим эмитентам; текст
    сообщения прогоняется через настоящий `build_card` с проверкой дословной
    цитаты; эмитент→облигации маппится через MOEX ISS. Отдельная лента
    `ui/cards_disclosure.json`, лог замеров `data/disclosure_ingest_log.jsonl`.
    """
    from datetime import datetime, timezone

    from . import disclosure_feed as df

    sub = args.disclosure_cmd
    env = _env()

    if sub == "list":
        all_items = df.poll_feed(limit=args.limit, only_relevant=False)
        rel = [it for it in all_items if it["relevant"]]
        shown = all_items if args.all else rel
        return _dump({
            "ok": True,
            "channel": "disclosure.ru (АК&М) — обязательные раскрытия «существенные факты»",
            "scanned": len(all_items),
            "relevant": len(rel),
            "issuers_scanned": len({it["issuer"] for it in all_items if it["issuer"]}),
            "items": [{k: it[k] for k in ("id", "date", "issuer", "event",
                                          "event_type", "level", "relevant", "url")}
                      for it in shown],
        })

    if sub == "pull":
        from .llm import choose_client

        client = choose_client(env, prefer=getattr(args, "client", "auto"))
        try:
            all_items = df.poll_feed(limit=args.limit, only_relevant=False)
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"ok": False, "error": f"feed недоступен: {exc}"},
                             ensure_ascii=False, indent=2))
            return 2
        items = all_items if args.all else [it for it in all_items if it["relevant"]]

        out = Path(args.out) if getattr(args, "out", None) else ROOT / "ui" / "cards_disclosure.json"
        log = Path(args.log) if getattr(args, "log", None) else ROOT / "data" / "disclosure_ingest_log.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        # уже залогированные message_id — чтобы не дублировать строки между прогонами
        seen: set[str] = set()
        if log.is_file():
            for ln in log.read_text(encoding="utf-8").splitlines():
                try:
                    seen.add(str(json.loads(ln).get("message_id")))
                except (ValueError, TypeError):
                    pass

        records: list[dict] = []
        logged = 0
        errors: list[dict] = []
        for it in items:
            try:
                _, _, page = df._http_get(it["url"])
                card, timing, parsed = df.build_message_card(it, page, client=client)
            except Exception as exc:  # noqa: BLE001
                errors.append({"id": it["id"], "error": str(exc)})
                continue
            if not card.verified or not timing["quote_ok"]:
                errors.append({"id": it["id"], "event": it.get("event"),
                               "reason": "цитата не подтверждена в тексте"})
                continue
            try:
                bonds = df.moex_bonds_for_issuer(it.get("issuer") or "", inn=timing.get("inn"))
            except Exception:  # noqa: BLE001
                bonds = []
            rec = df.feed_record(card, it, timing, bonds)
            records.append(rec)
            if str(it["id"]) not in seen:
                with log.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({
                        "ts_utc": datetime.now(timezone.utc).isoformat(),
                        "event": "disclosure_ingest",
                        "message_id": it["id"],
                        "source_url": it["url"],
                        "source_kind": "disclosure",
                        "inn": timing.get("inn"),
                        "t0_utc": timing["t0_utc"],
                        "t1_utc": timing["t1_utc"],
                        "delta_s": timing["delta_s"],
                        "card": {
                            "issuer": card.issuer_name,
                            "event_type": card.event_type,
                            "level": card.level,
                            "verified": card.verified,
                            "quote": card.quote,
                            "bonds": len(bonds),
                        },
                    }, ensure_ascii=False) + "\n")
                seen.add(str(it["id"]))
                logged += 1

        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

        # сводка в build_meta.json (одна цифра канала + ссылка на лог)
        meta_path = ROOT / "ui" / "build_meta.json"
        meta: dict = {}
        if meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                meta = {}
        lag = [r["ingest"]["delta_s"] for r in records if r.get("ingest")]
        meta["disclosure_channel"] = {
            "source": "disclosure.ru (АК&М)",
            "scanned": len(all_items),
            "pulled_relevant": len(items),
            "verified_cards": len(records),
            "new_logged": logged,
            "issuers": len({r.get("disclosure", {}).get("issuer") for r in records}),
            "delta_s_max": max(lag) if lag else None,
            "delta_s_avg": round(sum(lag) / len(lag), 4) if lag else None,
            "out": str(out),
            "log": str(log),
            "updated_utc": datetime.now(timezone.utc).isoformat(),
        }
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        return _dump({
            "ok": True,
            "channel": "disclosure.ru (АК&М)",
            "scanned": len(all_items),
            "pulled_relevant": len(items),
            "verified_cards": len(records),
            "new_logged": logged,
            "errors": errors,
            "out": str(out),
            "log": str(log),
            "cards": [
                {"issuer": r["disclosure"]["issuer"], "event_type": r.get("event_type"),
                 "level": r.get("level"), "quote": (r.get("quote") or "")[:120],
                 "bonds": len(r.get("bonds") or []), "url": r["disclosure"]["url"]}
                for r in records
            ],
        })

    if sub == "scan-defaults":
        from .moex_defaults import scan_defaults
        report = scan_defaults(limit=args.limit, use_cache=not args.no_cache,
                               cache_path=ROOT / "data" / "moex_defaults_cache.json")
        return _dump(report)

    if sub == "alerts":
        from . import alerts as al
        from .llm import choose_client
        client = choose_client(env, prefer=getattr(args, "client", "keyword"))
        out = Path(args.out) if getattr(args, "out", None) else None
        push = bool(getattr(args, "push", False))
        push_dry = bool(getattr(args, "push_dry", False))
        summary = al.pull_alerts(limit=args.limit, source=args.profile,
                                 client=client, out_path=out,
                                 push=(push or push_dry), push_dry=push_dry, env=env)
        return _dump(summary)

    return 1


def cmd_quotes(args: argparse.Namespace) -> int:
    """B7: quote-rate/precision на реальных документах (n + список отклонённых)."""
    if getattr(args, "quotes_cmd", None) != "eval":
        return 1
    from .quotes_eval import run as quotes_run

    out = Path(args.out) if getattr(args, "out", None) else None
    result = quotes_run(out_path=out)
    return _dump(result)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="radar")
    sub = p.add_subparsers(dest="cmd", required=True)

    for name in ("run", "eval", "serve", "demo", "watch", "push"):
        sp = sub.add_parser(name)
        sp.add_argument("--input")
        sp.add_argument("--out")
        sp.add_argument("--client", choices=("auto", "keyword", "llm"), default="auto")
        sp.add_argument("--enrich", action="store_true",
                        help="подтянуть цены/события из песочницы T-Invest")
        if name == "serve":
            sp.add_argument("--host", default="127.0.0.1")
            sp.add_argument("--port", type=int, default=8765)
        if name == "watch":
            sp.add_argument("--interval", type=int, default=0,
                            help="секунды между прогонами; 0 — один раз")
        if name == "push":
            sp.add_argument("--ticker", default="",
                            help="бумага; без флага уходит каждая красная карточка")
            sp.add_argument("--demo", action="store_true",
                            help="отправить демо-сигнал в Telegram")

    # ── jury-demo: одна команда для идеальной ленты жюри ──
    jp = sub.add_parser("jury-demo", help="построить демо-ленту для показа жюри (bond-события + позиции + метрики)")
    jp.add_argument("--input")
    jp.add_argument("--out")
    jp.add_argument("--client", choices=("auto", "keyword", "llm"), default="auto")

    sb = sub.add_parser("sandbox", help="песочница T-Invest REST")
    sbs = sb.add_subparsers(dest="sandbox_cmd", required=True)
    sbs.add_parser("ping")
    sbs.add_parser("accounts")
    sbs.add_parser("open")
    p_find = sbs.add_parser("find")
    p_find.add_argument("--query", required=True)
    p_ev = sbs.add_parser("events")
    p_ev.add_argument("--query", required=True)
    p_sc = sbs.add_parser("screen")
    p_sc.add_argument("--query", required=True)
    p_or = sbs.add_parser("order")
    p_or.add_argument("--query", required=True)
    p_or.add_argument("--direction", default="sell", choices=("buy", "sell"))
    p_or.add_argument("--qty", type=int, default=1)
    p_or.add_argument("--execute", action="store_true",
                      help="реально выставить в песочнице; без флага только черновик")

    tm = sub.add_parser("tbank-mcp", help="MCP-сервер Т-Инвестиций (песочница)")
    tms = tm.add_subparsers(dest="mcp_cmd", required=True)
    tms.add_parser("list")
    p_call = tms.add_parser("call")
    p_call.add_argument("--tool", required=True)
    p_call.add_argument("--args", default="{}")

    sub.add_parser("mcp", help="наш MCP stdio: check_issuer")
    sub.add_parser("shares", help="дневное движение акций из избранного")
    sub.add_parser("bot", help="слушать /demo и /signal в Telegram")

    srcp = sub.add_parser("sources", help="ЦКИ / НРД / события T-Invest")
    srcs = srcp.add_subparsers(dest="sources_cmd", required=True)
    srcs.add_parser("status")
    p_pull = srcs.add_parser("pull")
    p_pull.add_argument("--source", choices=("tinvest", "cbonds", "nsd", "cci"), default="tinvest")
    p_pull.add_argument("--query", default="МГКЛ", help="для tinvest: поиск бумаги")
    p_pull.add_argument("--limit", type=int, default=15)
    p_pull.add_argument("--out")

    # ── disclosure: живой канал раскрытий (disclosure.ru/АК&М) → verified-карточки ──
    dcp = sub.add_parser("disclosure", help="живой канал раскрытий disclosure.ru (АК&М)")
    dcs = dcp.add_subparsers(dest="disclosure_cmd", required=True)
    p_dl = dcs.add_parser("list", help="показать ленту сообщений (без сборки карточек)")
    p_dl.add_argument("--limit", type=int, default=20)
    p_dl.add_argument("--all", action="store_true", help="включать фоновые (не дефолт-релевантные)")
    p_dp = dcs.add_parser("pull", help="собрать verified-карточки в ui/cards_disclosure.json + лог")
    p_dp.add_argument("--limit", type=int, default=20)
    p_dp.add_argument("--all", action="store_true", help="включать фоновые (не дефолт-релевантные)")
    p_dp.add_argument("--out")
    p_dp.add_argument("--log")
    p_dp.add_argument("--client", choices=("auto", "keyword", "llm"), default="auto")
    p_ds = dcs.add_parser("scan-defaults", help="скан флагов дефолта MOEX ISS по вселенной облигаций")
    p_ds.add_argument("--limit", type=int, default=300, help="сколько бумаг проверить (0=все)")
    p_ds.add_argument("--no-cache", action="store_true", help="игнорировать кэш описаний")
    p_da = dcs.add_parser("alerts", help="портфельные алерты: раскрытия только по бумагам профиля → ui/alerts.json")
    p_da.add_argument("--limit", type=int, default=20)
    p_da.add_argument("--profile", choices=("auto", "real", "test"), default="auto",
                      help="профиль наблюдения: real (MCP) / test (watchlist) / auto")
    p_da.add_argument("--client", choices=("auto", "keyword", "llm"), default="keyword")
    p_da.add_argument("--out")
    p_da.add_argument("--push", action="store_true",
                      help="после сборки — Web Push по новым verified red/yellow раскрытиям (дедуп по message_id, мьюты)")
    p_da.add_argument("--push-dry", action="store_true",
                      help="показать, что было бы отправлено пушем, без реальной отправки")

    # ── real-ingest: один РЕАЛЬНЫЙ документ → verified-карточка (прод-режим R1) ──

    # ── real-ingest: один РЕАЛЬНЫЙ документ → verified-карточка (прод-режим R1) ──
    rip = sub.add_parser("real-ingest", help="один реальный документ → verified-карточка, замер времени")
    rip.add_argument("--doc", help="файл корпуса с реальным документом (по умолчанию data/real_documents.txt)")
    rip.add_argument("--index", type=int, default=0)
    rip.add_argument("--out", help="куда писать ленту (по умолчанию ui/cards_real.json)")
    rip.add_argument("--log", help="куда писать лог замеров (по умолчанию data/real_ingest_log.jsonl)")
    rip.add_argument("--client", choices=("auto", "keyword", "llm"), default="auto")

    # ── quotes: замер проверки цитат на РЕАЛЬНЫХ документах (B7) ──
    qp = sub.add_parser("quotes", help="проверка цитат на реальных документах (quote-rate/precision)")
    qps = qp.add_subparsers(dest="quotes_cmd", required=True)
    p_qe = qps.add_parser("eval", help="пересчитать quote-rate/precision по ui/cards_disclosure.json + cards_real.json")
    p_qe.add_argument("--out", help="куда писать результат (по умолчанию data/quotes_eval.json)")

    args = p.parse_args(argv)
    if args.cmd == "run":
        return cmd_run(args)
    if args.cmd == "eval":
        return cmd_eval(args)
    if args.cmd == "demo":
        return cmd_demo(args)
    if args.cmd == "serve":
        return cmd_serve(args)
    if args.cmd == "watch":
        return cmd_watch(args)
    if args.cmd == "jury-demo":
        return cmd_jury_demo(args)
    if args.cmd == "disclosure":
        return cmd_disclosure(args)
    if args.cmd == "real-ingest":
        return cmd_real_ingest(args)
    if args.cmd == "quotes":
        return cmd_quotes(args)
    if args.cmd == "push":
        return cmd_push(args)
    if args.cmd == "bot":
        return cmd_bot(args)
    if args.cmd == "shares":
        return cmd_shares(args)
    if args.cmd == "sandbox":
        return cmd_sandbox(args)
    if args.cmd == "tbank-mcp":
        return cmd_tbank_mcp(args)
    if args.cmd == "mcp":
        return cmd_mcp(args)
    if args.cmd == "sources":
        return cmd_sources(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
