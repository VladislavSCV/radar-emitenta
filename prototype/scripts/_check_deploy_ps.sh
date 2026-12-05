#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes root@201.51.28.119 'docker ps --format "{{.Names}} {{.Status}}" | grep deploy'
ls -la /home/vs/SCIENCE/Business/tb/prototype/data/e_disclosure_texts.txt 2>/dev/null || echo 'no corpus'
wc -c /home/vs/SCIENCE/Business/tb/prototype/data/e_disclosure_texts.txt 2>/dev/null || true
