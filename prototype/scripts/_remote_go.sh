#!/bin/bash
set -euo pipefail
rm -f /etc/nginx/sites-enabled/t-invest-rada
mkdir -p /opt/radar
if [ -f /opt/rada/run.py ]; then
  cp -a /opt/rada/. /opt/radar/
fi
tr -d '\r' < /tmp/_remote_up.sh > /opt/radar/scripts/_remote_up.sh
chmod 755 /opt/radar/scripts/_remote_up.sh
bash /opt/radar/scripts/_remote_up.sh
