#!/bin/bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype/public_demo
if [ ! -d .git ]; then
  git init -b main
fi
git add index.html cards.json .nojekyll demo.json
git -c user.email=demo@local -c user.name=demo commit -m "Public jury demo UI" || true

if gh repo view VladislavSCV/radar-emitenta-demo >/dev/null 2>&1; then
  git remote remove origin 2>/dev/null || true
  git remote add origin git@github.com:VladislavSCV/radar-emitenta-demo.git
  git push -u origin main
else
  gh repo create radar-emitenta-demo --public --source=. --remote=origin --push \
    --description "Демо UI Радар эмитента для жюри"
fi

# Enable Pages from root of main
gh api -X POST "repos/VladislavSCV/radar-emitenta-demo/pages" \
  -f build_type=legacy \
  -f source[branch]=main \
  -f source[path]=/ 2>/dev/null || \
gh api -X PUT "repos/VladislavSCV/radar-emitenta-demo/pages" \
  -f build_type=legacy \
  -f source[branch]=main \
  -f source[path]=/ 2>/dev/null || true

echo "URL candidate: https://vladislavscv.github.io/radar-emitenta-demo/"
gh api "repos/VladislavSCV/radar-emitenta-demo/pages" --jq '{html_url:.html_url,status:.status,cname:.cname}' || true
