#!/bin/bash
set -euo pipefail
mkdir -p /opt/radar
tar xzf /tmp/radar-deploy.tgz -C /opt/radar
sed -i 's/\r$//' /tmp/_remote_up.sh
cp /tmp/_remote_up.sh /opt/radar/scripts/_remote_up.sh
ENV=/opt/radar/.env
touch "$ENV"
chmod 600 "$ENV"
for kv in "CBONDS_LOGIN=test" "CBONDS_PASSWORD=test" "RADAR_CBONDS_SHOW_UNMATCHED=1" "RADAR_CBONDS_ALLOW_STALE=1"; do
  key="${kv%%=*}"
  if grep -q "^${key}=" "$ENV" 2>/dev/null; then
    sed -i "s|^${key}=.*|${kv}|" "$ENV"
  else
    printf '\n%s\n' "$kv" >> "$ENV"
  fi
done
bash /opt/radar/scripts/_remote_up.sh
echo REMOTE_UP_DONE
