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
Публичный адрес: https://t-invest-radar.duckdns.org/
Презентация: `docs/radar_emitenta_demo.pptx`, QR: `docs/qr_demo.png`.
Кнопка «Спросить ассистента» открывает Алису AI с готовым вопросом (не наш чат).
Если Яндекс отвечает 403 — см. `docs/yandex_fix.md`; демо работает с `--client keyword`.

Если в `data/e_disclosure_texts.txt` есть сообщения в указанном там формате, конвейер берёт их. Иначе — синтетический корпус `data/synthetic_corpus.txt` (15 вымышленных текстов для замера).

С ключом модели (файл `.env`, см. `.env.example`):

```bash
python3 -m radar eval --client auto
```

`auto` вызывает модель, если задан `LLM_API_KEY`; иначе правила по ключевым словам. Цитату всё равно сверяет код.

## T-Invest: sandbox / prod / MCP (честно)

| Контур | Переменная | Где в демо |
|---|---|---|
| События `GetBondEvents` | `T_INVEST_SANDBOX_TOKEN` → sandbox REST | да, при `build_live_demo.py` |
| Избранное / портфель | `T_INVEST_TOKEN` → боевой REST | да, при `sync_my_portfolio.py` |
| Публичный UI | нет токена | только статичный `cards.json` |
| MCP Т-Банка / наш `check_issuer` | CLI отдельно | **не в пути демо** |

```bash
.venv/bin/python scripts/sync_my_portfolio.py
.venv/bin/python scripts/build_live_demo.py
.venv/bin/python scripts/make_public_demo.py
```

Подробности: `docs/portfolio_setup.md`.

Песочница CLI:

```bash
.venv/bin/python run.py sandbox ping
.venv/bin/python run.py sandbox events --query МГКЛ
.venv/bin/python run.py tbank-mcp list   # MCP отдельно, не демо
.venv/bin/python run.py mcp              # наш check_issuer (stdio)
```

## Что внутри

- `src/radar/` — цитата, уровни, конвейер, REST sandbox/prod, MCP-клиент (не демо-путь)
- `tests/` — проверки цитат и конвейера
- `ui/` — макет push + статичные карточки
- `data/` — корпус / кэш портфеля
