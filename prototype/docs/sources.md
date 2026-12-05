# Откуда берём события (честно, 30.11)

Парсинг `e-disclosure.ru` (403) не используем. **НРД — не основной путь.** GetBondEvents уже в watch; рядом — **Cbonds demo**.

## Минутный watch

| Источник | В `watch_once` | Алерт |
|---|---|---|
| T-Invest GetBondEvents | да | red/yellow по TD/default |
| Акции (свечи) | да | `price_move` ±3% |
| **Cbonds `get_emission_default`** | **да** | red (дефолт/техдефолт/ковенант); TG + dedupe |
| НРД GetNews | да, если ключ | иначе skipped |

Cbonds demo ≠ ЦРКИ. Подпись на карточке честная.

Демо `test`/`test`: мало пересечений с Избранным, даты часто архивные → на сервере для хакатона:

```
CBONDS_LOGIN=test
CBONDS_PASSWORD=test
RADAR_CBONDS_SHOW_UNMATCHED=1
RADAR_CBONDS_ALLOW_STALE=1
```

## Команды

```bash
.venv/bin/python run.py sources status
.venv/bin/python run.py sources pull --source cbonds --limit 5
.venv/bin/python run.py watch
```
