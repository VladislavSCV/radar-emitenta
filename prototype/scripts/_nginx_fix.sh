#!/bin/bash
rm -f /etc/nginx/sites-enabled/t-invest-rada /etc/nginx/sites-enabled/t-invest-radar
ls /etc/nginx/sites-enabled
nginx -t
