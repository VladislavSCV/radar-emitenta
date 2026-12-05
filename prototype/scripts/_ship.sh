#!/bin/bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype
# Не тащим огромные медиа/секреты — иначе scp зависает на десятках МБ.
tar czf /tmp/radar-deploy.tgz \
  --exclude .venv --exclude node_modules --exclude .git \
  --exclude .env --exclude public_demo --exclude data/radar.db --exclude deploy/db.env \
  --exclude __pycache__ --exclude .pytest_cache \
  --exclude 'docs/*.wav' --exclude 'docs/*.mp3' --exclude 'docs/*.mp4' \
  --exclude '*.wav' --exclude '*.mp3' \
  .
ls -lh /tmp/radar-deploy.tgz
echo TAR_DONE
SCP_OPTS=(-o BatchMode=yes -o ConnectTimeout=30 -o ServerAliveInterval=15 -o ServerAliveCountMax=4)
scp "${SCP_OPTS[@]}" /tmp/radar-deploy.tgz root@201.51.28.119:/tmp/radar-deploy.tgz
echo SCP_DONE
scp "${SCP_OPTS[@]}" scripts/_remote_up.sh root@201.51.28.119:/tmp/_remote_up.sh
ssh "${SCP_OPTS[@]}" root@201.51.28.119 'bash -s' <<'EOF'
set -euo pipefail
pkill -f "rsync --server" || true
mkdir -p /opt/radar
tar xzf /tmp/radar-deploy.tgz -C /opt/radar
sed -i 's/\r$//' /tmp/_remote_up.sh
cp /tmp/_remote_up.sh /opt/radar/scripts/_remote_up.sh
# Cbonds demo flags для хакатона (не трогаем остальные секреты)
ENVF=/opt/radar/.env
touch "$ENVF"
chmod 600 "$ENVF"
grep -q '^CBONDS_LOGIN=' "$ENVF" || echo 'CBONDS_LOGIN=test' >> "$ENVF"
grep -q '^CBONDS_PASSWORD=' "$ENVF" || echo 'CBONDS_PASSWORD=test' >> "$ENVF"
grep -q '^RADAR_CBONDS_SHOW_UNMATCHED=' "$ENVF" || echo 'RADAR_CBONDS_SHOW_UNMATCHED=1' >> "$ENVF"
grep -q '^RADAR_CBONDS_ALLOW_STALE=' "$ENVF" || echo 'RADAR_CBONDS_ALLOW_STALE=1' >> "$ENVF"
bash /opt/radar/scripts/_remote_up.sh
EOF
echo DEPLOY_DONE
