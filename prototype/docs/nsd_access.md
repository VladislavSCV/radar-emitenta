# Доступ к НРД GetNews (хакатон)

> **СОСТОЯНИЕ НА СЕЙЧАС: ИСТОЧНИК ВЫКЛЮЧЕН (не живой).**
> В `.env` нет `NSD_API_KEY` / `NSD_JWT`, поэтому `sources status` → `nsd.auth_configured=false`,
> `watch` → `nsd.skipped="no_nsd_key"`. В ленту НРД ничего не добавляет и **как живой канал
> раскрытий не заявлен**. Ниже — как включить (нужен ключ тестового доступа). Пока ключа нет,
> единственный реальный путь сигнала — `python run.py real-ingest` (реальный документ, см.
> `data/real_ingest_log.jsonl`).

Цель: **полная автоматизация** ленты red/yellow по событию эмитента без копипаста в `e_disclosure_texts.txt`.

## Почему НРД
- Есть официальный REST API GetNews и **тестовый доступ до 14 дней**.
- Клиент уже в коде (`sources/nsd.py`), watch подключён (`nsd_watch.py`).
- ЦКИ без подписки отдаёт `reports=0`. Интерфакс — договор, не sandbox за 10 минут.

## Важно
Страница https://nsddata.ru/ru/products/2 — это **карточка продукта API NSD**, не кабинет. **Ключа там нет.**  
Ключ появляется только после заявки + входа: https://nsddata.ru/ru/lk/api-key («Мой API Key»; без логина пишет «необходимо Авторизоваться»).

Для нашего кода нужен доступ к **GetNews** (новостная лента), не только описание методов getSecurities.

## Заявка за ~10 минут

1. На любой странице nsddata.ru нажми красную **«Стать клиентом»** (верх справа).  
2. В окне выбери **«Получить доступ к информационным услугам НРД»** (иконка ракеты).  
3. Дальше: **«Тестовый доступ»** (не «Боевой»).  
4. Продукт: **GetNews** / новостные ленты (если в списке только API NSD — можно указать его + в комментарии GetNews).  
5. Заполни форму → **«Отправить заявку»**.  
6. Дождись письма/активации.  
7. **Вход** (passport.moex.com) → открой https://nsddata.ru/ru/lk/api-key → скопируй ключ.

Почта поддержки: `informservices_support@nsd.ru`  
FAQ: https://nsddata.ru/ru/faq  

## Куда вписать (без публикации секретов)

В `prototype/.env`:

```env
NSD_API_KEY=...ваш_ключ...
# или
NSD_JWT=...

# если тестовая коллекция не пересекается с вашим Избранным:
RADAR_NSD_SHOW_UNMATCHED=1
```

Имена переменных — как в `sources/nsd.py` / `.env.example`.

## Проверка после ключа

```bash
cd prototype
.venv/bin/python run.py sources status
# nsd.ok=true, news>0

.venv/bin/python run.py sources pull --source nsd --limit 15
# пишет data/sandbox_events.txt

.venv/bin/python run.py watch
# в ответе: nsd_checked, nsd_alerts; карточки в ui/cards.json
# Telegram — если заданы TELEGRAM_* и сеть до api.telegram.org
```

Без ключа watch **не падает**: `nsd_skipped=no_nsd_key`.

## Честно до ключа
Автомат «НРД → карточка → TG» в коде готов, но **без ключа/JWT лента НРД пустая**.  
GetBondEvents и ценовые алерты работают отдельно и раскрытием не являются.
