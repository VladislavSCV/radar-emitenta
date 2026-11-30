#!/bin/bash
echo "HTTP_IP"
curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: 201.51.28.119' http://127.0.0.1/
echo "HTTP_DOMAIN_LOCAL"
curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: t-invest-radar.duckdns.org' http://127.0.0.1/
echo "WATCH"
docker logs deploy-watch-1 --tail 30
