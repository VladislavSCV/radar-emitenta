# Runbook: деплой и восстановление «Радара эмитента»

Операционка для финала 5.12 и на случай сбоя на сцене. Всё — **только** про наш стек
`deploy-*` / `/opt/radar`. На сервере `201.51.28.119` живут и чужие проекты
(`ryadom`, `contentops`, `fib*`) — их **не трогать**: никаких `docker system prune`,
`docker compose down` без `-p deploy`, массовых `restart`.

Доступ к серверу — по SSH **из WSL** (PowerShell SSH флапает):

```bash
wsl -d Ubuntu -- bash -lc "cd /home/vs/SCIENCE/Business/tb/prototype && bash scripts/<script>.sh"
```

> В PowerShell шум «localhost proxy» глушим так:
> `... 2>&1 | Select-String -NotMatch "localhost proxy"`

---

## 0. Где что лежит

| Что | Где |
|---|---|
| Сайт (живой) | https://t-invest-radar.duckdns.org/ → nginx :443 → app-контейнер `127.0.0.1:8780` |
| UI и лента | `/opt/radar/ui/` (`index.html`, `cards.json`, `build_meta.json`) — bind-mount в `deploy-app-1` и `deploy-watch-1` в `/app/ui` |
| Данные | `/opt/radar/data/` (`demo_portfolio.json`, `demo_corpus.txt`, `radar.db`) |
| Python-код | `/opt/radar/src/radar/` (после правок нужен **rebuild app**) |
| Пароль БД | `/opt/radar/deploy/db.env` (файл `.env`, не корневой `.env`!) |
| **Эталон курируемой ленты** | `/opt/radar/data/demo_snapshot/{cards.json,build_meta.json}` |
| Compose | `deploy/docker-compose.prod.yml`, проект **`-p deploy`** |

Контейнеры: `deploy-app-1` (сайт), `deploy-db-1` (Postgres), `deploy-watch-1`
(`run.py watch --interval 60`, пересобирает `ui/` каждые 60 с).

**Важно:** на время показа жюри `deploy-watch-1` **остановлен** (`restart: unless-stopped`,
поэтому сам не поднимется после ребута) — иначе он затрёт курируемую ленту живым шумом.
Эталон ленты сохранён в `demo_snapshot/`.

---

## 1. Восстановить курируемую ленту (если что-то её затёрло)

Самый частый сбой: кто-то поднял `watch`, и `cards.json` перезаписался. Чиним одной командой
(снимок уже лежит на сервере):

```bash
wsl -d Ubuntu -- bash -lc "ssh root@201.51.28.119 '
  docker stop deploy-watch-1 >/dev/null 2>&1 || true
  cp -a /opt/radar/data/demo_snapshot/cards.json      /opt/radar/ui/cards.json
  cp -a /opt/radar/data/demo_snapshot/build_meta.json /opt/radar/ui/build_meta.json
  curl -s http://127.0.0.1:8780/cards.json | python3 -c \"import sys,json;d=json.load(sys.stdin);print(\\\"cards:\\\",len(d),\\\"first:\\\",d[0][\\\"instrument_name\\\"])\"
'"
```

Ожидаемо: `cards: 5 first: Монополия 001P-06`. Сайт отдаёт файлы из `ui/` без ребилда.

Если снимок потерян — пересобрать с локальной машины (см. §3, `_deploy_ui.sh`) и заново
сохранить снимок:

```bash
ssh root@201.51.28.119 'mkdir -p /opt/radar/data/demo_snapshot && \
  cp -a /opt/radar/ui/cards.json /opt/radar/ui/build_meta.json /opt/radar/data/demo_snapshot/'
```

---

## 2. Live-демо с персональным слоем (по желанию на финале)

Сейчас у боевого токена **0 облигационных позиций** → персональный блок «Для тебя» нечего
показать. Поэтому и в статике, и в live персональный слой идёт на **помеченном демо-портфеле**
(`RADAR_DEMO_PORTFOLIO=1`), бейдж «ДЕМО-ДАННЫЕ · пример портфеля». Живой `GetBondEvents` при
этом остаётся боевым.

### Вариант A — безопасный (по умолчанию, рекомендуется на сцену)
`watch` остановлен, лента = `demo_snapshot`. Ничего не делаем. Это текущее состояние.

### Вариант B — реально «живой» прогон событий
Включаем `RADAR_DEMO_PORTFOLIO=1` и поднимаем `watch` — карточки будут из живого
`GetBondEvents`, а «Для тебя» — из демо-портфеля. **Риск:** если сейчас нет свежих
bond-событий, лента может оказаться пустой/другой. Перед выходом на сцену проверить глазами.

```bash
# 1) включить флаг демо-портфеля в боевом .env
ssh root@201.51.28.119 "grep -q '^RADAR_DEMO_PORTFOLIO=' /opt/radar/.env \
  && sed -i 's/^RADAR_DEMO_PORTFOLIO=.*/RADAR_DEMO_PORTFOLIO=1/' /opt/radar/.env \
  || echo 'RADAR_DEMO_PORTFOLIO=1' >> /opt/radar/.env"

# 2) поднять watch (НЕ трогая app/db)
ssh root@201.51.28.119 "cd /opt/radar && \
  docker compose -p deploy -f deploy/docker-compose.prod.yml --env-file deploy/db.env \
  up -d --no-deps watch"

# 3) подождать один цикл (60с), затем посмотреть ленту
sleep 65
curl -s https://t-invest-radar.duckdns.org/cards.json | python3 -c "import sys,json;d=json.load(sys.stdin);print('cards:',len(d));[print(' ',c['level'],c['instrument_name'],'verified',c['verified']) for c in d]"
```

Флаг `RADAR_DEMO_PORTFOLIO=1` меняется только в `.env`; watch перечитывает его при старте —
поэтому `up -d --no-deps watch` (пересоздаст контейнер с новым env).

### Вернуться к безопасному состоянию (сразу после демо / при проблеме)

```bash
ssh root@201.51.28.119 "docker stop deploy-watch-1 >/dev/null 2>&1 || true; \
  cp -a /opt/radar/data/demo_snapshot/cards.json      /opt/radar/ui/cards.json && \
  cp -a /opt/radar/data/demo_snapshot/build_meta.json /opt/radar/ui/build_meta.json && \
  echo restored"
```

> Флаг `RADAR_DEMO_PORTFOLIO` после демо можно оставить =1: на статике он не влияет
> (лента из снимка), а на живой прогон — только добавляет персональный слой на демо-портфеле.

---

## 3. Редеплой кода / UI

### 3a. Только UI + лента (без ребилда, секунды)
`scripts/_deploy_ui.sh` — пересобирает курируемую ленту (`run.py jury-demo`) и копирует
`index.html`, `cards.json`, `build_meta.json`, `demo_portfolio.json`. Код не трогает.

```bash
wsl -d Ubuntu -- bash -lc "cd /home/vs/SCIENCE/Business/tb/prototype && bash scripts/_deploy_ui.sh"
```

После — **обязательно** обновить снимок (§1, второй блок команд).

### 3b. Полный деплой (правки Python → ребилд app)
`scripts/_deploy_jury.sh` — бэкап `ui/`+`src/`, стоп `watch`, копирование UI+кода+данных,
`build app` + `up -d --no-deps app` (с `--env-file deploy/db.env`, иначе пароль БД пустой →
рестарт-луп), проверка живого сайта.

```bash
wsl -d Ubuntu -- bash -lc "cd /home/vs/SCIENCE/Business/tb/prototype && bash scripts/_deploy_jury.sh"
```

Проверка, что живой код совпал с локальным (важно после правок `__main__.py`/`issuer_mcp.py`):

```bash
ssh root@201.51.28.119 'curl -s "http://127.0.0.1:8780/api/mcp?issuer=%D0%9C%D0%93%D0%9A%D0%9B" | python3 -c "import sys,json;d=json.load(sys.stdin);print(d[\"tool\"],\"total\",d[\"total\"],\"red\",d[\"red\"])"'
```

---

## 4. Грабли (проверено на практике)

- **Пароль БД.** Compose поднимать только с `--env-file deploy/db.env`. Без него app стартует
  с пустым `RADAR_DB_PASSWORD` → `deploy-app-1` в рестарт-лупе, сайт 502.
- **PowerShell + вложенные кавычки.** Сложные `python -c "..."` через PowerShell ломаются —
  кладём в `.sh`-файл и запускаем через `bash scripts/<file>.sh`.
- **`watch` затирает ленту.** На показ он должен быть `stop`. Курируемая лента = `demo_snapshot`.
- **`.env` ≠ `deploy/db.env`.** Флаги продукта (`RADAR_DEMO_PORTFOLIO`) — в `/opt/radar/.env`.
- **Цитата проверяется кодом** — если в ленте карточка без `verified`, это баг данных,
  не «фича»: в пайплайне нет цитаты → карточка не должна уходить в ленту.

---

## 5. Чек перед выходом на сцену (2 минуты)

```bash
# 1) сайт и лента
curl -s -o /dev/null -w 'index:%{http_code}\n' https://t-invest-radar.duckdns.org/
curl -s https://t-invest-radar.duckdns.org/cards.json | python3 -c "import sys,json;d=json.load(sys.stdin);print('cards',len(d),'first',d[0]['instrument_name'],'verified',d[0]['verified'])"
# 2) персональный слой + бейдж демо-данных в DOM — открыть site, проверить #demo-pos-badge
# 3) MCP
curl -s "https://t-invest-radar.duckdns.org/api/mcp?issuer=%D0%9C%D0%93%D0%9A%D0%9B" | python3 -c "import sys,json;d=json.load(sys.stdin);print('mcp total',d['total'],'red',d['red'])"
# 4) контейнеры: app Up, watch Exited, db Up
ssh root@201.51.28.119 "docker ps -a --format '{{.Names}} | {{.Status}}' | grep deploy-"
```
