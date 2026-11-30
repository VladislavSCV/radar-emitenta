#!/bin/bash
set -euo pipefail
docker cp /tmp/__main__.py deploy-watch-1:/app/src/radar/__main__.py
docker cp /tmp/__main__.py deploy-app-1:/app/src/radar/__main__.py
docker restart deploy-watch-1 deploy-app-1
sleep 2
docker ps --filter name=deploy- --format '{{.Names}} {{.Status}}'
