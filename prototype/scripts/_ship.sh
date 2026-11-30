#!/bin/bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype
tar czf /tmp/radar-deploy.tgz \
  --exclude .venv --exclude node_modules --exclude .git \
  --exclude public_demo --exclude data/radar.db --exclude deploy/db.env \
  --exclude __pycache__ --exclude .pytest_cache .
echo TAR_DONE
scp -o BatchMode=yes /tmp/radar-deploy.tgz root@201.51.28.119:/tmp/radar-deploy.tgz
echo SCP_DONE
scp -o BatchMode=yes scripts/_remote_up.sh root@201.51.28.119:/tmp/_remote_up.sh
ssh -o BatchMode=yes root@201.51.28.119 'bash -s' <<'EOF'
set -euo pipefail
pkill -f "rsync --server" || true
mkdir -p /opt/radar
tar xzf /tmp/radar-deploy.tgz -C /opt/radar
sed -i 's/\r$//' /tmp/_remote_up.sh
cp /tmp/_remote_up.sh /opt/radar/scripts/_remote_up.sh
bash /opt/radar/scripts/_remote_up.sh
EOF
echo DEPLOY_DONE
