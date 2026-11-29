# Откуда берём события (честно)

Парсинг `e-disclosure.ru` не используем (403 / условия). Только официальные API.

| Источник | Что даёт | Статус у нас |
|---|---|---|
| **ЦКИ Мосбиржи** (`iss.moex.com/iss/cci/...`) | корпоративные отчёты/раскрытия | клиент есть; **без подписки reports=0** (проверено) |
| **НРД GetNews / API NSD** (`nsddata.ru`) | новости и раскрытия | клиент есть; нужен `NSD_API_KEY` или `NSD_JWT` (тест до 14 дней) |
| **Интерфакс шлюз** | лента e-disclosure | платный договор, без ключа не подключаем |
| **T-Invest GetBondEvents** | купоны, оферты, коды E/TD/D | **живой сейчас** (песочница) |

## Команды

```bash
.venv/bin/python run.py sources status
.venv/bin/python run.py sources pull --source tinvest --query МГКЛ
.venv/bin/python run.py run --input data/live_events.txt --client llm --enrich
```

## Как получить полный текст раскрытий

1. ЦКИ: тестовый доступ / подписка, затем `CCI_USER` + `CCI_PASSWORD` в `.env`.
2. НРД: заявка на nsddata.ru → ключ в `NSD_API_KEY` или JWT в `NSD_JWT`.
3. До этого на демо: T-Invest события + ручные тексты в `e_disclosure_texts.txt`.
