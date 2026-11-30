#!/usr/bin/env bash
set -euo pipefail
src=/home/vs/SCIENCE/Business/tb/prototype
rsync -az -e ssh \
  --exclude .venv --exclude node_modules --exclude .git \
  --exclude public_demo --exclude data/radar.db --exclude deploy/db.env \
  --exclude __pycache__ --exclude .pytest_cache \
  "$src/" root@201.51.28.119:/opt/radar/
ssh -o BatchMode=yes root@201.51.28.119 bash /opt/radar/scripts/_remote_up.sh
