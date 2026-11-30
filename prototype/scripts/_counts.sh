#!/bin/bash
docker exec deploy-db-1 psql -U radar -d radar -c "select count(*) as runs from runs;"
docker exec deploy-db-1 psql -U radar -d radar -c "select count(*) as comments from comments;"
docker ps --filter name=deploy- --format '{{.Names}} {{.Status}}'
