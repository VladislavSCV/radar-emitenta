from pathlib import Path

p = Path(__file__).resolve().parents[1] / ".env"
for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
    raw = line
    s = line.strip()
    if not s or s.startswith("#") or "=" not in s:
        continue
    k, _, v = s.partition("=")
    k = k.strip()
    v = v.strip().strip('"').strip("'")
    if "TOKEN" in k.upper() or "INVEST" in k.upper():
        print(f"L{i}: key={k!r} set={bool(v)} len={len(v)} has_space={(' ' in v)} starts={v[:4]+'…' if v else ''}")
