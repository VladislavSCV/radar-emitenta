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


def _write_cards(cards, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cards_to_dicts(cards), ensure_ascii=False, indent=2),
                   encoding="utf-8")


def _dump(obj) -> int:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))
    return 0


def _env() -> dict:
    return load_env(ROOT / ".env")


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


def cmd_serve(args: argparse.Namespace) -> int:
    ui = ROOT / "ui"
    cards_file = ui / "cards.json"
    if not cards_file.is_file():
        env = _env()
        cards, _, _ = run(client=choose_client(env, prefer=args.client), env=env)
        _write_cards(cards, cards_file)

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(ui), **k)

        def log_message(self, fmt, *log_args):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % log_args))

    host, port = args.host, args.port
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"http://{host}:{port}/  (карточки из {cards_file.name})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstop")
    return 0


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
        from .sources import cci_status, nsd_status
        return _dump({
            "cci": cci_status(env),
            "nsd": nsd_status(env),
            "tinvest": {"ok": bool(env.get("T_INVEST_SANDBOX_TOKEN")),
                        "role": "живой запасной канал событий облигаций"},
        })
    if args.sources_cmd == "pull":
        out = Path(args.out) if args.out else ROOT / "data" / "live_events.txt"
        source = args.source
        messages = []
        meta = {"source": source}
        try:
            if source == "tinvest":
                from .sources import pull_bond_event_messages
                messages = pull_bond_event_messages(env, args.query, limit=args.limit)
                meta["query"] = args.query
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


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="radar")
    sub = p.add_subparsers(dest="cmd", required=True)

    for name in ("run", "eval", "serve", "demo"):
        sp = sub.add_parser(name)
        sp.add_argument("--input")
        sp.add_argument("--out")
        sp.add_argument("--client", choices=("auto", "keyword", "llm"), default="auto")
        sp.add_argument("--enrich", action="store_true",
                        help="подтянуть цены/события из песочницы T-Invest")
        if name == "serve":
            sp.add_argument("--host", default="127.0.0.1")
            sp.add_argument("--port", type=int, default=8765)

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

    srcp = sub.add_parser("sources", help="ЦКИ / НРД / события T-Invest")
    srcs = srcp.add_subparsers(dest="sources_cmd", required=True)
    srcs.add_parser("status")
    p_pull = srcs.add_parser("pull")
    p_pull.add_argument("--source", choices=("tinvest", "nsd", "cci"), default="tinvest")
    p_pull.add_argument("--query", default="МГКЛ", help="для tinvest: поиск бумаги")
    p_pull.add_argument("--limit", type=int, default=15)
    p_pull.add_argument("--out")

    args = p.parse_args(argv)
    if args.cmd == "run":
        return cmd_run(args)
    if args.cmd == "eval":
        return cmd_eval(args)
    if args.cmd == "demo":
        return cmd_demo(args)
    if args.cmd == "serve":
        return cmd_serve(args)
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
