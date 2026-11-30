from pathlib import Path

env_path = Path(__file__).resolve().parents[1] / ".env"
keys = []
for line in env_path.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("#") or "=" not in line:
        continue
    k, _, v = line.partition("=")
    keys.append((k.strip(), bool(v.strip()), len(v.strip())))
print("keys:")
for k, has, n in keys:
    print(f"  {k}: set={has} len={n}")
