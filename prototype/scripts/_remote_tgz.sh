#!/bin/bash
ls -lh /tmp/radar-deploy.tgz 2>/dev/null || echo NO_TGZ
ps -ef | grep -E 'scp|sshd' | grep -v grep | head
