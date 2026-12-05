# Статус живых каналов (честно, без «живого» фейка)

Дата: 2026-12-03. Правило: **не выдаём демо/песочницу за живой канал.** Ниже — что реально работает,
что выключено и почему, и как это проверить одной командой.

## Сводка

| Канал | Состояние | Живой? | Доказательство |
|---|---|---|---|
| **Канал раскрытий `disclosure.ru` (АК&М)** — `disclosure pull` | **РЕАЛЬНЫЙ**: публичная лента «существенные факты», дословный текст сообщения | да | `ui/cards_disclosure.json`, `data/disclosure_ingest_log.jsonl`, `sources status → disclosure.live=true` |
| Флаги дефолта MOEX ISS — `disclosure scan-defaults` | **РЕАЛЬНЫЙ**: `HASDEFAULT`/`HASTECHNICALDEFAULT` по вселенной облигаций | да | `data/moex_defaults_scan.json`, `sources status → moex_defaults` |
| Реальный документ → карточка (`real-ingest`) | **РЕАЛЬНЫЙ** (текст со страницы, открываемый URL) | да, ручной/по расписанию | `data/real_ingest_log.jsonl`, `ui/cards_real.json`, `ui/build_meta.json → real_event` |
| НРД GetNews (раскрытия) | **ВЫКЛЮЧЕН**: нет `NSD_API_KEY`/`NSD_JWT` | нет | `docs/nsd_access.md` (баннер), `sources status → nsd.auth_configured=false` |
| Cbonds | **DEMO** (публичные `test/test`) и **убран из живого пути** | нет | `RADAR_CBONDS_ENABLE` по умолчанию выкл.; `sources status → cbonds.live=false` |
| T-Invest GetBondEvents | **ПЕСОЧНИЦА**, код исполнения (TD/D), не текст раскрытия | нет (это API статусов) | карточки помечаются `evidence="api_execution_code"` |
| Непрерывный/ночной опрос раскрытий | **poll есть** (`disclosure pull`), cron-расписание не зарегистрировано | да (ручной / по cron) | `data/disclosure_ingest_log.jsonl` (Δt по каждому сообщению) |
| `data/sandbox_events.txt` | **ПЕСОЧНИЦА/ДЕМО-события** (переименован из `live_events.txt`) | нет | имя файла + содержимое (`cbonds://…`, demo) |

## A1. Реальный документ → verified-карточка (R1)
Один реальный документ дословно прогнан по настоящему конвейеру (`build_card` + проверка дословной
цитаты), замер «документ → карточка» записан отдельно, демо-ленту не трогает.

```bash
.venv/bin/python run.py real-ingest            # модель (полный прод-путь), δt ~10–18 c (сеть LLM)
.venv/bin/python run.py real-ingest --client keyword   # детерминированное ядро, δt ~0.01 c
```
Лог: `data/real_ingest_log.jsonl` (источник → t0 → t1 → Δt → карточка). Лента: `ui/cards_real.json`
(`source: real_document`, `sha256` документа). `ui/build_meta.json → real_event.delta_s`.
Документ: `data/real_documents.txt` (МГКЛ 001Р-07, Ведомости 30.10.2026, `source_kind=media`).

> Честно: источник — **публикация СМИ**, не сообщение ЦРКИ/e-disclosure. Текст и цитата — дословно
> со страницы по открываемой ссылке. e-disclosure.ru отдаёт 403, ключа НРД нет (см. A2).

## A1b. Живой канал раскрытий `disclosure.ru` (АК&М) — по многим эмитентам
Публичная лента «Опубликованные сообщения эмитентов» (обязательные раскрытия «существенные факты»),
server-rendered HTML, без авторизации/капчи. Конвейер: разбор ленты → дословный текст сообщения →
настоящий `build_card` с **проверкой дословной цитаты** → маппинг эмитента на облигации через MOEX ISS.

```bash
.venv/bin/python run.py disclosure list --limit 20         # показать ленту (scanned/relevant)
.venv/bin/python run.py disclosure pull --limit 20         # собрать verified-карточки (LLM ~13 c/карта)
.venv/bin/python run.py disclosure pull --client keyword   # детерминированное ядро (~0.01 c/карта)
.venv/bin/python run.py disclosure scan-defaults --limit 200 --no-cache   # флаги дефолта MOEX
```
Выход: `ui/cards_disclosure.json` (`source: disclosure_feed`, `evidence: disclosure_message`,
`bonds`, `ingest`), лог `data/disclosure_ingest_log.jsonl` (источник → t0 → t1 → Δt → карточка),
сводка `ui/build_meta.json → disclosure_channel`. `sources status → disclosure.live=true`.

Проверено на живой ленте (03.12.2026): 2 verified-карточки — АО «Монополия» (право досрочного
погашения; ИНН 7810766685; 7 облигаций) и АО «Авто Финанс Банк» (рейтинговое действие; ИНН
5503067018; 22 облигации). Цитаты — дословные подстроки текста сообщения (`quote_ok=true`).

> Честно: это **не** e-disclosure/ЦРКИ и не НРД, а агрегатор обязательных раскрытий АК&М
> (`disclosure.ru`); берём только публичные страницы, вежливо (UA, пауза, кэш, дедуп по
> `message_id`), без обхода авторизации/капчи. Источник явно помечен в карточке.

### Широта бумаг — флаги дефолта MOEX ISS
`scan-defaults` берёт по каждой бумаге `HASDEFAULT`/`HASTECHNICALDEFAULT`. Вселенная корпоративных
облигаций — **3469**; равномерная выборка 200 (по всей вселенной, не первые N) дала **35** бумаг
с флагом дефолта (`data/moex_defaults_scan.json`). Полный скан: `--limit 0` (кэш ускоряет повторы).

## A2. НРД — выключен и не заявлен как живой
```bash
.venv/bin/python run.py sources status        # nsd.auth_configured=false, nsd.live=false
```
Нужен тестовый доступ GetNews (`docs/nsd_access.md`). Без ключа `watch` возвращает
`nsd.skipped="no_nsd_key"`, в ленту ничего не добавляет.

## A3. Cbonds — demo, вне живого пути
```bash
.venv/bin/python run.py sources status        # cbonds.live=false, role="demo/test ..."
```
`scan_cbonds_defaults()` в `watch` теперь вызывается только при `RADAR_CBONDS_ENABLE=1`.
По умолчанию канал дефолтов не из Cbonds. Прямой `sources pull --source cbonds` остаётся ручным
и помечается «демо Cbonds; не e-disclosure».

## A4. GetBondEvents ≠ новость о дефолте
Текст «сообщения» для событий API синтезируется из кода исполнения (`TD/D`). Поэтому такие карточки:
- помечаются `evidence="api_execution_code"`;
- **не** считаются подтверждённым фактом: `verified=false`, уровень понижается до «внимание»;
- в `unknown` пишется: «источник — код исполнения API, а не текст эмитента; это повод проверить
  раскрытие, а не подтверждённый дефолт».

Красный сигнал о дефолте рождается из **реального текста** (путь A1), а не из кода `TD/D`.

## A5. Реальный опрос раскрытий + замер задержки
Есть реальный опрос источника раскрытий: `disclosure pull` тянет ленту `disclosure.ru` и пишет
`data/disclosure_ingest_log.jsonl` со задержкой «источник → t0 → карточка → t1 → Δt» по каждому
сообщению (LLM-клиент ~13 c, keyword-ядро ~0.01 c). Непрерывность/ночь = cron-запуск `disclosure pull`
(самовольно не регистрируем). Формулировки «пишем первым в 3 ночи» не используются.

## A6. `live_events.txt` → `sandbox_events.txt`
Файл переименован в `data/sandbox_events.txt` (это песочница/демо). Обновлены ссылки в
`run.py sources pull` (дефолт), `scripts/live_probe.py`, `scripts/build_jury_demo.py`,
`scripts/live_run.sh`, `docs/nsd_access.md`.
