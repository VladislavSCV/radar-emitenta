#!/usr/bin/env bash
set -euo pipefail
cd /opt/radar
docker compose -f /opt/radar/deploy/docker-compose.prod.yml --env-file /opt/radar/deploy/db.env logs app --tail 100
echo '==== watch ===='
docker compose -f /opt/radar/deploy/docker-compose.prod.yml --env-file /opt/radar/deploy/db.env logs watch --tail 60
