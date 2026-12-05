#!/bin/bash
set -euo pipefail
ls -lh /tmp/radar-deploy.tgz
gzip -t /tmp/radar-deploy.tgz
mkdir -p /opt/radar
tar xzf /tmp/radar-deploy.tgz -C /opt/radar
sed -i 's/\r$//' /tmp/_remote_up.sh
cp /tmp/_remote_up.sh /opt/radar/scripts/_remote_up.sh
ENVF=/opt/radar/.env
touch "$ENVF"
chmod 600 "$ENVF"
grep -q '^CBONDS_LOGIN=' "$ENVF" || echo 'CBONDS_LOGIN=test' >> "$ENVF"
grep -q '^CBONDS_PASSWORD=' "$ENVF" || echo 'CBONDS_PASSWORD=test' >> "$ENVF"
grep -q '^RADAR_CBONDS_SHOW_UNMATCHED=' "$ENVF" || echo 'RADAR_CBONDS_SHOW_UNMATCHED=1' >> "$ENVF"
grep -q '^RADAR_CBONDS_ALLOW_STALE=' "$ENVF" || echo 'RADAR_CBONDS_ALLOW_STALE=1' >> "$ENVF"
# sanity: code landed
test -f /opt/radar/src/radar/cbonds_watch.py
test -f /opt/radar/src/radar/sources/cbonds.py
bash /opt/radar/scripts/_remote_up.sh
echo DEPLOY_DONE
