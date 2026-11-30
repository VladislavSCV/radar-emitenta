#!/bin/bash
set -euo pipefail
docker cp /tmp/_remote_sync.py deploy-watch-1:/tmp/_remote_sync.py
docker exec deploy-watch-1 python /tmp/_remote_sync.py
