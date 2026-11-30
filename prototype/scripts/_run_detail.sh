#!/bin/bash
docker exec deploy-db-1 psql -U radar -d radar -c "select id, outcome, left(detail, 400) from runs order by id desc limit 2;"
