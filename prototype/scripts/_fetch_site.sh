#!/bin/bash
curl -sS -m 20 -o /tmp/radar_body.html -w 'code:%{http_code}\n' http://201.51.28.119/
python3 -c 'import re; t=open("/tmp/radar_body.html",encoding="utf-8",errors="replace").read(); m=re.search(r"<title>(.*?)</title>", t); print(m.group(1) if m else "no-title")'
