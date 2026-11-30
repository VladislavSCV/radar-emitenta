from pathlib import Path

p = Path(__file__).resolve().parents[1] / "scripts" / "build_live_demo.py"
text = p.read_text(encoding="utf-8")
old = '''    queries: list[tuple[str, str]] = []
    if port and port.get("bonds"):
        for b in port["bonds"]:
            q = b.get("ticker") or b.get("name") or ""
            if q:
                queries.append((q, b.get("uid") or b.get("figi") or ""))
    # всегда добираем сильные рыночные кейсы
    for q in FALLBACK_QUERIES:
        if not any(q.lower() in x[0].lower() or x[0].lower() in q.lower() for x in queries):
            queries.append((q, ""))
'''
new = '''    queries: list[tuple[str, str]] = []
    # 1) облигации из Избранного / портфеля
    for b in (port or {}).get("bonds") or []:
        q = b.get("name") or b.get("ticker") or ""
        # ОФЗ в MVP не приоритет — корпы сначала
        if q.upper().startswith("ОФЗ") or str(b.get("ticker") or "").startswith("SU"):
            continue
        if q:
            queries.append((q, b.get("uid") or b.get("figi") or ""))
    for f in (port or {}).get("favorites") or []:
        q = f.get("name") or f.get("ticker") or ""
        if q.upper().startswith("ОФЗ") or str(f.get("ticker") or "").startswith("SU"):
            continue
        if q and not any(q == x[0] for x in queries):
            queries.append((q, f.get("uid") or f.get("figi") or ""))
    # 2) сильные рыночные кейсы для защиты
    for q in FALLBACK_QUERIES:
        if not any(q.lower() in x[0].lower() or x[0].lower() in q.lower() for x in queries):
            queries.append((q, ""))
'''
if old not in text:
    raise SystemExit("queries block missing")
p.write_text(text.replace(old, new, 1), encoding="utf-8")
print("build_live_demo prefers favorites corps")
