#!/bin/bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype/public_demo
if [ ! -d .git ]; then
  git init -b main
  git remote add origin git@github.com:VladislavSCV/radar-emitenta-demo.git
fi
# только статика; .env сюда не копируется
git add index.html cards.json learn.html .nojekyll demo.json build_meta.json 2>/dev/null || \
  git add index.html cards.json learn.html .nojekyll demo.json
git -c user.email=demo@local -c user.name=demo commit -m "Public jury demo UI (static, no secrets)" || true
git push --force origin main

gh api -X PUT "repos/VladislavSCV/radar-emitenta-demo/pages" \
  -f build_type=legacy \
  -f source[branch]=main \
  -f source[path]=/ >/dev/null 2>&1 || true

echo "URL: https://vladislavscv.github.io/radar-emitenta-demo/"
