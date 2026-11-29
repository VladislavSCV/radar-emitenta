# Прототип «Радар эмитента»

ИИ предлагает тип события и цитату, код проверяет дословность и цифры, собирает карточку.

## Запуск

Из папки `prototype`:

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/python -m pytest tests -q
.venv/bin/python run.py demo          # корпус → карточки → цены песочницы
.venv/bin/python run.py serve
```

Откройте http://127.0.0.1:8765/ — лента постов в стиле Пульса (`ui/cards.json`).
Публичное демо (QR): https://vladislavscv.github.io/radar-emitenta-demo/
Презентация: `docs/radar_emitenta_demo.pptx`, QR: `docs/qr_demo.png`.
Кнопка «Спросить ассистента» открывает Алису AI с готовым вопросом (не наш чат).
Если Яндекс отвечает 403 — см. `docs/yandex_fix.md`; демо работает с `--client keyword`.

Если в `data/e_disclosure_texts.txt` есть сообщения в указанном там формате, конвейер берёт их. Иначе — синтетический корпус `data/synthetic_corpus.txt` (15 вымышленных текстов для замера).

С ключом модели (файл `.env`, см. `.env.example`):

```bash
python3 -m radar eval --client auto
```

`auto` вызывает модель, если задан `LLM_API_KEY`; иначе правила по ключевым словам. Цитату всё равно сверяет код.

## Песочница Т-Инвестиций и MCP

Токен песочницы — в `.env` как `T_INVEST_SANDBOX_TOKEN` (кабинет Т-Инвестиций → токен API, контур песочницы). Боевой счёт не используется: хост только `sandbox-invest-public-api.tbank.ru`.

Нужны сертификаты Минцифры в системе или файлы `.cer` в `prototype/certs/`.

```bash
.venv/bin/python run.py sandbox ping
.venv/bin/python run.py sandbox screen --query МГКЛ
.venv/bin/python run.py sandbox events --query МГКЛ
.venv/bin/python run.py sandbox order --query МГКЛ --direction sell
.venv/bin/python run.py tbank-mcp list
```

`order` без `--execute` печатает черновик заявки и ничего не отправляет.

Наш MCP-инструмент `check_issuer` (для Cursor / Claude Desktop) — только факты с проверенной цитатой, без торговли:

```bash
.venv/bin/python run.py mcp
```

Пример конфига: `docs/mcp_cursor.example.json`. Официальный MCP Т-Инвестиций: `https://sandbox-invest-public-api.tbank.ru/mcp` (Streamable HTTP, `Authorization: Bearer`).

## Что внутри

- `src/radar/` — цитата, уровни, конвейер, песочница REST, MCP Т-Инвестиций, наш `check_issuer`
- `tests/` — проверки, в том числе замер ≥90% цитат на 15 синтетических сообщениях
- `ui/` — эмулятор push и карточка
- `data/` — корпус сообщений
