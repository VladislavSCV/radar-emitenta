#!/bin/bash
set -e
echo "PWD_CHECK"
ls -d /opt/radar || echo "NO_RADAR"
echo "DOCKER"
docker ps --format '{{.Names}} {{.Status}}' || true
echo "PORTS"
ss -ltn | head -n 30 || true
