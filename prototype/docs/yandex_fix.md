# Яндекс GPT: 403 PermissionDenied

Симптом: `Permission to [resource-manager.folder b1g…, …] denied`.

Проверить по порядку:
1. Платёжный аккаунт Yandex Cloud пополнен и активен (не «ожидает оплаты»).
2. API-ключ создан для сервисного аккаунта **в том же каталоге**, что `YANDEX_FOLDER_ID`.
3. У сервисного аккаунта роль `ai.languageModels.user` на этом каталоге.
4. После пополнения подождать 5–15 минут и снова:  
   `PYTHONPATH=src .venv/bin/python -c "from pathlib import Path; from radar.corpus import load_env; from radar.llm import RealLLMClient; e=RealLLMClient(load_env(Path('.env'))).extract('Эмитент не исполнил обязательство по выплате купона.'); print(e.event_type, e.error or 'ok')"`

Пока 403 — демо идёт на `KeywordClient` + живые цены песочницы:  
`python run.py demo --client keyword`
