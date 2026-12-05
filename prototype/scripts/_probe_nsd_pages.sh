#!/usr/bin/env bash
set -euo pipefail
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36'
for url in \
  'https://nsddata.ru/ru/products/2' \
  'https://nsddata.ru/ru/products/getnews/33' \
  'https://nsddata.ru/ru' \
  'https://nsddata.ru/ru/lk/api-key' \
  'https://nsddata.ru/ru/faq'
do
  f="/tmp/nsd_$(echo "$url" | sed 's#[^a-zA-Z0-9]#_##g').html"
  code=$(curl -sS -m 25 -A "$UA" -L -o "$f" -w '%{http_code}' "$url" || echo err)
  echo "==== $code $url ===="
  echo "file=$f size=$(wc -c < "$f" 2>/dev/null || echo 0)"
  python3 - <<PY
from pathlib import Path
import re
p=Path("$f")
if not p.is_file():
    print("missing")
    raise SystemExit
t=p.read_text(encoding="utf-8", errors="replace")
print("title:", re.search(r"<title[^>]*>(.*?)</title>", t, re.I|re.S).group(1).strip() if re.search(r"<title", t, re.I) else "-")
for pat in ["Стать клиентом", "тестов", "api-key", "GetNews", "войти", "личн", "ключ", "API"]:
    if pat.lower() in t.lower():
        print("hit:", pat)
print(t[:500].replace("\n"," ")[:500])
PY
done
