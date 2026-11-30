from pathlib import Path
p = Path(__file__).resolve().parents[1] / ".env"
print("lines:", len(p.read_text(encoding="utf-8").splitlines()))
for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
    s = line.strip()
    if not s:
        print(f"L{i}: (empty)")
        continue
    if s.startswith("#"):
        print(f"L{i}: #comment")
        continue
    if "=" in s:
        k = s.split("=", 1)[0].strip()
        v = s.split("=", 1)[1].strip()
        print(f"L{i}: {k} len={len(v)}")
    else:
        print(f"L{i}: NO_EQ {s[:20]!r}")
