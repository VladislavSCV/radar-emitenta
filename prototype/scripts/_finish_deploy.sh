#!/bin/bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype
HOST=root@201.51.28.119
OPTS=(-o BatchMode=yes -o ConnectTimeout=30 -o ServerAliveInterval=15)

# ensure LF endings on scripts we send
sed -i 's/\r$//' scripts/_remote_up.sh scripts/_remote_unpack_up.sh scripts/_ship.sh

scp "${OPTS[@]}" /tmp/radar-deploy.tgz scripts/_remote_up.sh scripts/_remote_unpack_up.sh "$HOST:/tmp/"
ssh "${OPTS[@]}" "$HOST" 'bash /tmp/_remote_unpack_up.sh'
echo FINISH_OK
