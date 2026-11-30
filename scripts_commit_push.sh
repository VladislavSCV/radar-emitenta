#!/usr/bin/env bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb
git add -A
# keep secrets and huge audio out
git rm -r --cached --ignore-unmatch prototype/docs/_hackathon_audio.wav prototype/.env prototype/deploy/db.env prototype/data/my_portfolio.json prototype/ui/cards.json >/dev/null 2>&1 || true
MSG_FILE=$(mktemp)
printf '%s\n' 'Собрать живой радар к чеку 3.12: MCP, акции/валюты, Telegram и материалы защиты.' > "$MSG_FILE"
git commit -F "$MSG_FILE"
rm -f "$MSG_FILE"
git push -u origin HEAD
git status -sb
git log -1 --format='%h %s'
