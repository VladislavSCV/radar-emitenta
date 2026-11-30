#!/bin/bash
echo "PS"
docker ps -a --format '{{.Names}} {{.Status}}' | grep -E 'radar|deploy' || true
echo "IMAGES"
docker images --format '{{.Repository}}:{{.Tag}} {{.CreatedSince}}' | head -n 20
echo "BUILD"
ps -ef | grep -E 'docker|buildkit' | grep -v grep | head -n 15 || true
echo "NGINX"
ls -l /etc/nginx/sites-enabled/t-invest-radar || true
