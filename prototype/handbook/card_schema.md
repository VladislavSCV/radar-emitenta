# Формат карточки события (JSON)

Строится в `src/radar/card.py` (`build_card(...).to_json()`). Кодировка UTF-8.

| Поле | Тип | Смысл |
|---|---|---|
| issuer_name | string | Эмитент (может быть "") |
| instrument_name | string | Выпуск облигаций (может быть "") |
| level | "red" \| "yellow" \| "info" | red: неисполнение/задержка выплаты, технический дефолт; yellow: тихая просадка цены; info: остальное важное. Определяется правилами |
| event_type | string \| null | payment_default, payment_delay, technical_default, price_drop, offer, rating_action, management_change, terms_change, major_deal; null, если событие не найдено |
| headline | string | Одна строка для push |
| what_happened | string | Простыми словами |
| quote | string | Дословная цитата; "" если проверка не пройдена |
| quote_position | {"start": int, "end": int} \| null | Позиции в исходном тексте (end не включительно) для подсветки; null без цитаты |
| source_url | string | Ссылка на источник |
| source_date | string | Дата источника (ISO) |
| unknown | string[] | Чего мы не знаем |
| deadline | "YYYY-MM-DD" \| null | Дата оферты/окна подачи, если есть в тексте |
| verified | bool | true только если цитата найдена в тексте И суммы/даты в объяснении есть в источнике |
| warnings | string[] | Причины отказа или непроверенности |

Правило для интерфейса: при `verified=false` не показывать карточку как подтверждённый факт, показывать `warnings`. Нет цитаты, нет факта.

Пример:

```json
{"issuer_name": "ООО «Вымышленный Эмитент-1»", "instrument_name": "Вымышленный-БО-01",
 "level": "red", "event_type": "payment_default", "headline": "Выплата не исполнена",
 "what_happened": "Эмитент сообщил: ...", "quote": "...",
 "quote_position": {"start": 180, "end": 270}, "source_url": "synthetic://x",
 "source_date": "2026-11-24", "unknown": ["..."], "deadline": null,
 "verified": true, "warnings": []}
```
