#!/bin/bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype
sed -i 's/\r$//' scripts/_remote_verify.sh
scp -o BatchMode=yes -o ConnectTimeout=30 scripts/_remote_verify.sh root@201.51.28.119:/tmp/_remote_verify.sh
ssh -o BatchMode=yes -o ConnectTimeout=30 root@201.51.28.119 bash /tmp/_remote_verify.sh
