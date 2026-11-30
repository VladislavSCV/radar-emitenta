#!/bin/bash
echo "LISTENERS"
ss -ltnp | grep -E ':80|:443' || true
echo "NGINX"
ls /etc/nginx/sites-enabled 2>/dev/null || true
echo "CADDY"
ls /etc/caddy 2>/dev/null || true
echo "RADAR_FILES"
ls /opt/radar | head
echo "COMPOSE"
cd /opt/radar && docker compose -f deploy/docker-compose.prod.yml ps || true
