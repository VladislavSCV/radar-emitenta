#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
"$PY" -m pip install -q 'qrcode[pil]'
"$PY" scripts/make_public_demo.py 'https://vladislavscv.github.io/radar-emitenta-demo'
cp -f ui/cards.json public_demo/cards.json
cd public_demo
git add index.html learn.html cards.json demo.json
git status
git commit -m 'Bank-grade UI: personal signal, LLM prompts, minute timestamps.'
git push origin main
echo DONE
