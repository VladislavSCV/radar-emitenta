# Радар эмитента — архитектурная схема

> Снимок архитектуры на 04.12.2026. Код: `src/radar/`, UI: `ui/`, деплой: `deploy/`.
> Диаграммы ниже рендерятся прямо на GitHub (Mermaid).

## 1. Компоненты и потоки данных

```mermaid
flowchart LR
  subgraph Sources[Источники данных]
    MCP[T-Invest MCP<br/>портфель / избранное]
    EVT[GetBondEvents REST<br/>события эмитентов]
    CORP[Корпус текстов раскрытий<br/>e-disclosure / синтетика]
    CB[Cbonds<br/>демо-база]
  end

  subgraph Pipeline[Конвейер · Python · run.py watch]
    FETCH[Сбор событий]
    AI[LLM: тип события + цитата]
    VER[Код: дословная проверка цитаты<br/>и сумм/дат]
    LVL[Правила важности<br/>red / yellow / info]
    DEDUP[Дедуп по fingerprint]
  end

  subgraph Storage[Хранение]
    PG[(Postgres 16<br/>журнал · дедуп)]
  end

  subgraph Serve[Отдача]
    API[HTTP-сервер<br/>ThreadingHTTPServer :8780]
    PWA[PWA: index.html + sw.js<br/>офлайн-кэш]
    PUSH[In-app push / Web Push]
  end

  MCP --> FETCH
  EVT --> FETCH
  CORP --> FETCH
  CB --> FETCH
  FETCH --> AI --> VER --> LVL --> DEDUP --> PG
  PG --> API --> PWA
  API --> PUSH
```

## 2. Путь одного события (главный принцип «нет цитаты — нет факта»)

```mermaid
sequenceDiagram
  participant SRC as Источник
  participant AI as LLM
  participant CODE as Код-валидатор
  participant DB as Postgres
  participant UI as PWA
  SRC->>AI: текст раскрытия / событие эмитента
  AI->>CODE: тип события + цитата (гипотеза модели)
  CODE->>CODE: цитата есть в тексте дословно? суммы/даты сходятся?
  alt цитата НЕ подтверждена
    CODE-->>SRC: событие отброшено (нет цитаты — нет факта)
  else подтверждено
    CODE->>CODE: правила важности → red / yellow / info
    CODE->>DB: fingerprint → дедуп → карточка
    DB->>UI: карточка: цитата + ссылка на источник + «что значит для тебя»
  end
```

## 3. Компоненты и ответственность

| Слой | Модули (`src/radar/`) | Что делает | REAL / ДЕМО |
|---|---|---|---|
| Источники | `tinvest_mcp.py`, `tinvest.py`, `disclosure_feed.py`, `corpus.py`, `cbonds_watch.py` | Портфель/избранное (MCP), события облигаций (`GetBondEvents`), тексты раскрытий, демо-база Cbonds | REAL — MCP и события; ДЕМО — корпус/Cbonds |
| Извлечение | `agent.py`, `llm.py`, `quote.py`, `dates.py` | LLM предлагает тип события и цитату; код сверяет дословность цитаты и цифры | REAL — код-валидация; LLM-ключ через `.env` |
| Правила | `levels.py`, `signals.py`, `freshness.py` | Уровень важности (red/yellow/info) **правилами, не моделью**; дедуп/свежесть | REAL |
| Карточка | `card.py`, `narrate.py`, `enrich.py` | Сборка карточки, блок «что это значит для тебя» | REAL; персональный слой на демо-портфеле |
| Хранение | `store.py` | Postgres (`DATABASE_URL`) в проде, SQLite — тесты/запасной путь; журнал «нового нет» | REAL |
| Отдача | `__main__.py` (`ThreadingHTTPServer` :8780) | HTTP API + раздача PWA | REAL |
| Клиент | `ui/index.html`, `ui/sw.js` | PWA, офлайн-кэш последних карточек, push | REAL |
| Уведомления | `push.py`, `notify.py`, `alerts.py` | In-app push / Web Push | REAL (механика); пуш банка в демо — макет |
| MCP-сервер | `issuer_mcp.py`, `agent_mcp.py` | Наш `check_issuer` (MCP stdio) — отдельно от демо-пути | REAL |

## 4. Развёртывание

```mermaid
flowchart TB
  U[Пользователь / браузер] -->|HTTPS| RP[Reverse-proxy<br/>TLS · duckdns]
  RP --> APP[app: ThreadingHTTPServer :8780]
  APP --> DB[(db: postgres:16-alpine)]
  W[watch: run.py watch --interval 60] --> DB
  W --> EXT[Внешние REST/MCP]
  subgraph VPS[VPS в РФ · docker compose]
    RP
    APP
    DB
    W
  end
```

- Оркестрация: `deploy/docker-compose.prod.yml` — сервисы `db` (Postgres 16), `app` (порт `127.0.0.1:8780`), `watch` (цикл раз в 60 с), сверху reverse-proxy с TLS.
- Публичный адрес: `https://t-invest-radar.duckdns.org/`.
- Секреты — только в `.env` (в git **не** попадает, есть только `.env.example`).

## 5. Что осознанно НЕ в схеме (границы)

- Нет автосбора с e-disclosure/ФНС/судов (403 не скрейпим) — корпус текстов собирается вручную/синтетикой.
- Нет прод-пуша через инфраструктуру банка — пуш-картинка в демо является макетом.
- Нет автоматической интеграции с ЦРКИ.
- Не торговый робот, не ИИР: продукт показывает «что проверить», а не «что купить/продать».
