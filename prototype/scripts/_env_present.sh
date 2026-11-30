#!/bin/bash
if [ -f /opt/radar/.env ]; then echo ENV_FILE_YES; else echo ENV_FILE_NO; fi
if [ -f /opt/rada/.env ]; then echo RADA_ENV_YES; else echo RADA_ENV_NO; fi
docker exec deploy-watch-1 python -c 'import os; print("token", bool(os.environ.get("T_INVEST_TOKEN"))); print("llm", bool(os.environ.get("LLM_API_KEY")))'
