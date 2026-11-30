#!/bin/bash
set -euo pipefail
docker exec deploy-db-1 psql -U radar -d radar -c "select count(*) as comments from comments;"
cd /opt/radar
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml up -d
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml ps
