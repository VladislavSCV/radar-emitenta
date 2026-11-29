#!/bin/bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype

echo "=== tests ==="
.venv/bin/python -m pytest tests -q

echo "=== demo corpus + llm + enrich (live MGKL prices) ==="
.venv/bin/python run.py demo --client llm --enrich

echo "=== pack public_demo ==="
PUBLIC_URL="https://vladislavscv.github.io/radar-emitenta-demo/"
.venv/bin/python scripts/make_public_demo.py "$PUBLIC_URL"

echo "=== publish ==="
bash scripts/publish_demo.sh

echo "=== done ==="
ls -la docs/qr_demo.png public_demo/
