"""Harden weak product copy in pulse.py + ui/index.html."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def patch_pulse() -> None:
    p = ROOT / "src" / "radar" / "pulse.py"
    text = p.read_text(encoding="utf-8")

    reps = [
        (
            '''def build_motivators(card: Card) -> list[str]:
    """Короткие сподвижки без банковского и API-сленга."""
    out = [
        "Не нужно самим искать раскрытие: суть и цитата уже здесь.",
        "Можно сразу открыть бумагу или спросить ассистента Т‑Инвестиций готовым вопросом.",
    ]
    if card.level in {"red", "yellow"}:
        out.insert(0, "Стоит хотя бы глянуть: событие касается выплат или условий по облигации.")
    return out
''',
            '''def build_motivators(card: Card) -> list[str]:
    """Короткие сподвижки без банковского и API-сленга."""
    paper = card.instrument_name or card.issuer_name or "вашей бумаги"
    out = [
        "Суть и цитата уже собраны — не нужно самим искать раскрытие.",
        "Можно сразу открыть бумагу или задать готовый вопрос ассистенту.",
    ]
    if card.level == "red":
        out.insert(0, f"По {paper} событие уровня «Важно»: сначала проверьте сроки и статус выплаты.")
    elif card.level == "yellow":
        out.insert(0, f"По {paper} стоит заглянуть: событие может касаться условий выпуска.")
    return out
''',
        ),
        (
            '        next_step = "Если ясности по выплате нет, агент бы снизил риск и ждал следующего подтверждённого раскрытия."\n',
            '        next_step = "Если новой даты выплаты нет, агент бы не наращивал позицию и ждал следующего официального сообщения."\n',
        ),
        (
            '            f"Осторожный режим: если бумага занимает {share}% портфеля, агент бы сначала сократил неопределённость и не наращивал риск.",\n',
            '            f"Осторожный режим: при доле {share}% агент бы сначала снял неопределённость и не наращивал позицию.",\n',
        ),
        (
            '''def build_my_signals(card: Card) -> dict[str, Any]:
    total = 4 if card.level == "red" else 3
    accepted = 3 if card.level == "red" else 2
    red = 1 if card.level == "red" else 0
    yellow = 1 if card.level in {"red", "yellow"} else 0
    return {
        "total": total,
        "accepted": accepted,
        "red": red,
        "yellow": yellow,
        "false_alarms": 1,
        "quality": f"{round(accepted / total * 100)}% полезных сигналов в демо-истории",
        "note": "Легкая демо-история сигналов; в проде считается по вашим бумагам и фактическим исходам.",
    }
''',
            '''def build_my_signals(card: Card) -> dict[str, Any]:
    # Демо-журнал: честно помечаем как демо, без «полезных %» как KPI
    total = 4 if card.level == "red" else 3
    verified_n = 3 if card.verified else 2
    red = 1 if card.level == "red" else 0
    yellow = 1 if card.level in {"red", "yellow"} else 0
    return {
        "total": total,
        "accepted": verified_n,
        "red": red,
        "yellow": yellow,
        "false_alarms": 1,
        "quality": "Демо-журнал: сколько сигналов пришло и сколько прошло проверку цитаты.",
        "note": "В проде — история по вашим бумагам и фактическим исходам. Сейчас это макет доверия.",
    }
''',
        ),
        (
            '''def build_event_thread(card: Card) -> dict[str, Any]:
    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    event_name = _EVENT_HUMAN.get(card.event_type or "", card.headline or "Событие по бумаге")
    paper = card.instrument_name or card.issuer_name or ticker
    holders = 128 if card.level == "red" else 64
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        comments = [
            f"У меня тоже {paper}. Сначала смотрю, есть ли новая дата выплаты.",
            "Важно не паниковать: сначала цитата и факт, потом уже решение.",
            "Если эмитент молчит дольше пары дней — это уже другой уровень внимания.",
            "Кто-то сверял с другими выпусками того же эмитента?",
        ]
    elif card.event_type == "offer":
        comments = [
            f"По {paper} главное — не пропустить дедлайн оферты.",
            "Без условий участия обсуждать бессмысленно: сначала открыть выпуск.",
            "Кто уже смотрел, это put или call и до какой даты окно?",
        ]
    else:
        comments = [
            f"По {paper} пока больше вопросов, чем ясности.",
            "Смотрел бы на следующее официальное раскрытие, а не на шум в ленте.",
            "Полезно сравнить новость с тем, что уже заложено в цену.",
        ]
    return {
        "thread_key": f"{ticker}:{card.event_type or 'event'}",
        "title": f"Общее обсуждение: {event_name}",
        "subtitle": "Персональный верх поста у каждого свой, обсуждение события общее.",
        "privacy": "Позиции и суммы не показываются автоматически.",
        "comments_hint": "Здесь держатели этой бумаги могут обсудить событие и обменяться наблюдениями.",
        "comments": comments,
        "holders_in_thread": holders,
        "reactions": {"useful": holders // 3, "watching": holders // 2, "questions": max(3, holders // 10)},
    }
''',
            '''def build_event_thread(card: Card) -> dict[str, Any]:
    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    event_name = _EVENT_HUMAN.get(card.event_type or "", card.headline or "Событие по бумаге")
    paper = card.instrument_name or card.issuer_name or ticker
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        comments = [
            f"У меня тоже {paper}. Сначала смотрю, есть ли новая дата выплаты.",
            "Сначала цитата и факт — потом уже решение. Не из ленты.",
            "Если эмитент молчит дольше пары дней — это уже другой уровень внимания.",
            "Кто сверял с другими выпусками того же эмитента?",
        ]
    elif card.event_type == "offer":
        comments = [
            f"По {paper} главное — не пропустить дедлайн оферты.",
            "Без условий участия обсуждать бессмысленно: сначала открыть выпуск.",
            "Кто уже смотрел: put или call и до какой даты окно?",
        ]
    else:
        comments = [
            f"По {paper} пока больше вопросов, чем ясности.",
            "Смотрел бы на следующее официальное раскрытие, а не на шум в ленте.",
            "Полезно сравнить новость с тем, что уже заложено в цену.",
        ]
    return {
        "thread_key": f"{ticker}:{card.event_type or 'event'}",
        "title": f"Общее обсуждение: {event_name}",
        "subtitle": "Верх поста у каждого свой. Низ — общий разговор держателей одной бумаги.",
        "privacy": "Позиции и суммы не показываются автоматически.",
        "comments_hint": "Демо-комментарии по типу события. В проде — живой тред держателей без раскрытия сумм.",
        "comments": comments,
        "holders_in_thread": None,
        "reactions": None,
        "demo": True,
    }
''',
        ),
        (
            '''def build_assistant_suggestions(card: Card) -> list[str]:
    paper = card.instrument_name or card.issuer_name or "этой бумаге"
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        return [
            f"Объясни простыми словами, что означает задержка выплаты по {paper}.",
            f"На какие сроки и статусы мне смотреть по {paper} после такого события?",
            f"Какие ещё официальные сообщения по {paper} мне проверить прямо сейчас?",
        ]
''',
            '''def build_assistant_suggestions(card: Card) -> list[str]:
    paper = card.instrument_name or card.issuer_name or "этой бумаге"
    if card.event_type == "payment_default":
        return [
            f"Объясни простыми словами, что значит неисполнение выплаты по {paper}.",
            f"На какие сроки и статусы мне смотреть по {paper} после такого события?",
            f"Какие ещё официальные сообщения по {paper} мне проверить прямо сейчас?",
        ]
    if card.event_type in {"payment_delay", "technical_default"}:
        return [
            f"Объясни простыми словами, что означает задержка выплаты по {paper}.",
            f"На какие сроки и статусы мне смотреть по {paper} после такого события?",
            f"Какие ещё официальные сообщения по {paper} мне проверить прямо сейчас?",
        ]
''',
        ),
        (
            '    body = f"{pithy} Открыть: что случилось и что можно сделать."\n',
            '    body = f"{pithy}. В посте — цитата, ваша позиция и что проверить первым."\n',
        ),
        (
            '''    if et in {"payment_default", "payment_delay", "technical_default"}:
        return (
            f"У вас в демо-портфеле {qty} шт. {paper} "
            f"(номинал ≈ {notional:,} ₽). Ближайший купон по позиции "
            f"≈ {coupon:,} ₽. Это около {snap.get('portfolio_share_pct')}% портфеля. Событие про выплату: имеет смысл открыть бумагу, "
            f"проверить дату купона и спросить ассистента, что изменилось. "
            f"Это не совет покупать или продавать."
        ).replace(",", " ")
''',
            '''    if et in {"payment_default", "payment_delay", "technical_default"}:
        return (
            f"У вас в демо-портфеле {qty} шт. {paper} "
            f"(номинал ≈ {notional:,} ₽). Ближайший купон по позиции "
            f"≈ {coupon:,} ₽ — это около {snap.get('portfolio_share_pct')}% портфеля. "
            f"Событие про выплату: откройте бумагу, проверьте дату купона и новое сообщение эмитента. "
            f"Это не совет покупать или продавать."
        ).replace(",", " ")
''',
        ),
        (
            '''    llm_text = ask_for_you(client, card, snap)
    if llm_text:
        card.for_you = llm_text
        card.for_you_source = "llm"
    else:
        card.for_you = build_for_you_rules(card, snap)
        card.for_you_source = "rules"
    return card
''',
            '''    llm_text = ask_for_you(client, card, snap)
    rules = build_for_you_rules(card, snap)
    # LLM иногда обрезает мысль — для демо берём правила, если текст слабый
    weak = (
        not llm_text
        or len(llm_text) < 80
        or not llm_text.rstrip().endswith((".", "!", "?"))
        or "демо-портфел" not in llm_text.lower() and "позици" not in llm_text.lower() and "шт" not in llm_text.lower()
    )
    if llm_text and not weak:
        card.for_you = llm_text
        card.for_you_source = "llm"
    else:
        card.for_you = rules
        card.for_you_source = "rules"
    return card
''',
        ),
    ]

    for old, new in reps:
        if old not in text:
            raise SystemExit(f"pulse block not found:\n{old[:80]!r}")
        text = text.replace(old, new, 1)

    # Better quote from Примечание when current quote is generic wrapper
    needle = "    card.quote = _humanize_client_text(card.quote)\n"
    inject = '''    card.quote = _humanize_client_text(card.quote)
    note = _api_field(card.source_text, "Примечание")
    if note and card.source_text and (
        not card.quote
        or len(card.quote) < 40
        or "просрочка обязательств" in (card.quote or "").lower()
    ):
        # берём живой фрагмент из примечания, если он есть в source_text
        frag = note if len(note) <= 220 else note[:217] + "…"
        if frag in card.source_text or frag.rstrip("…") in card.source_text:
            card.quote = frag
'''
    if needle not in text:
        raise SystemExit("quote humanize not found")
    text = text.replace(needle, inject, 1)

    p.write_text(text, encoding="utf-8")
    print("pulse.py hardened")


def patch_ui() -> None:
    p = ROOT / "ui" / "index.html"
    text = p.read_text(encoding="utf-8")
    reps = [
        (
            '''      <div class="callout">
        <b>Оставайтесь в Т‑Инвестициях</b>
        <p class="muted" style="margin:0 0 10px">Бумага, портфель и ассистент банка — в один клик. Вопрос для нейронки уже готов; торговых советов мы не даём.</p>
        <div class="actions">
          <button class="btn main" id="ask" type="button">Спросить ассистента</button>
''',
            '''      <div class="callout">
        <b>Следующий шаг</b>
        <p class="muted" style="margin:0 0 10px">Бумага и портфель — в Т‑Инвестициях. Готовый вопрос на демо уходит в Алису (вместо чата банка). Торговых советов нет.</p>
        <div class="actions">
          <button class="btn main" id="ask" type="button">Задать вопрос</button>
''',
        ),
        (
            '''      <div class="comments">
        <h3>Комментарии</h3>
        <div class="cinput"><div class="ava" style="width:32px;height:32px;font-size:12px">В</div><input placeholder="Ваш комментарий…" disabled></div>
        <div class="comment"><div class="ava" style="width:28px;height:28px;font-size:11px">И</div><div class="bubble"><b>Инвестор_ВДО</b>Наконец ссылка на бумагу прямо в посте — сразу открыл график.</div></div>
        <div class="comment"><div class="ava" style="width:28px;height:28px;font-size:11px">Н</div><div class="bubble"><b>hold_bonds</b>Пуш короткий, а детали в Пульсе. Ассистенту кинул готовый вопрос — удобно.</div></div>
      </div>
''',
            '''      <div class="comments" id="thread-comments">
        <h3>Комментарии в общем треде</h3>
        <div class="cinput"><div class="ava" style="width:32px;height:32px;font-size:12px">В</div><input placeholder="Ваш комментарий…" disabled></div>
      </div>
''',
        ),
        (
            '''      <div class="card">
        <b>Ещё от автора</b>
        <a class="more" href="#"><span>сегодня</span>Как мы проверяем цитату из документа</a>
        <a class="more" href="#"><span>вчера</span>Что делать, если задержали купон</a>
        <a class="more" href="#"><span>27.11</span>Зачем смотреть несколько выпусков одного эмитента</a>
      </div>
''',
            '''      <div class="card">
        <b>Как это устроено</b>
        <p class="sub" style="margin:8px 0 0">Событие → цитата → проверка кодом → персональный верх → общий тред. Push на демо эмулирован.</p>
      </div>
''',
        ),
        (
            '  $("#what").textContent="Простыми словами — что случилось. Ниже цитата из документа и куда нажать дальше.";',
            '  $("#what").textContent=c.what_happened||c.headline||"—";',
        ),
        (
            '''  $("#thread-sub").textContent=th.subtitle||"Персональный верх поста у каждого свой, обсуждение общее.";
  var rx=th.reactions||{};
  $("#thread-meta").textContent=(th.holders_in_thread?("В треде ~"+th.holders_in_thread+" держателей · "):"")
    +(rx.useful!=null?("полезно "+rx.useful+" · "):"")
    +(rx.watching!=null?("следят "+rx.watching+" · "):"")
    +(rx.questions!=null?("вопросов "+rx.questions):"");
  $("#thread-privacy").textContent=th.privacy||"Позиции и суммы не показываются автоматически.";
''',
            '''  $("#thread-sub").textContent=th.subtitle||"Верх поста персональный. Низ — общий.";
  $("#thread-meta").textContent=th.comments_hint||(th.demo?"Демо-тред по типу события.":"");
  $("#thread-privacy").textContent=th.privacy||"Позиции и суммы не показываются автоматически.";
  var tc=$("#thread-comments");
  if(tc){
    var old=tc.querySelectorAll(".comment");
    old.forEach(function(n){n.remove()});
    (th.comments||[]).forEach(function(txt,i){
      var row=document.createElement("div");
      row.className="comment";
      var av=document.createElement("div");
      av.className="ava";
      av.style.width="28px";av.style.height="28px";av.style.fontSize="11px";
      av.textContent=["А","Б","В","Г"][i%4];
      var bub=document.createElement("div");
      bub.className="bubble";
      bub.innerHTML="<b>Держатель</b>"+String(txt).replace(/</g,"");
      row.appendChild(av);row.appendChild(bub);
      tc.appendChild(row);
    });
  }
''',
        ),
        (
            '''  fillFacts("#my-signals",[
    ms.total!=null?{k:"Сигналов в журнале",v:String(ms.total)}:null,
    ms.accepted!=null?{k:"Подтверждены / полезны",v:String(ms.accepted)}:null,
    ms.red!=null?{k:"Красных",v:String(ms.red)}:null,
    ms.yellow!=null?{k:"Жёлтых",v:String(ms.yellow)}:null,
    ms.false_alarms!=null?{k:"Ложных тревог",v:String(ms.false_alarms)}:null
  ].filter(Boolean));
''',
            '''  fillFacts("#my-signals",[
    ms.total!=null?{k:"Сигналов в демо-журнале",v:String(ms.total)}:null,
    ms.accepted!=null?{k:"С проверенной цитатой",v:String(ms.accepted)}:null,
    ms.red!=null?{k:"Красных",v:String(ms.red)}:null,
    ms.yellow!=null?{k:"Жёлтых",v:String(ms.yellow)}:null,
    ms.false_alarms!=null?{k:"Ложных тревог",v:String(ms.false_alarms)}:null
  ].filter(Boolean));
''',
        ),
        (
            '''  fillList("#unknown", (c.unknown||[]).filter(function(u){
    return !/модель|API|песочниц|fallback|правил/i.test(u||"");
  }));
''',
            '''  fillList("#unknown", c.unknown||[]);
''',
        ),
        (
            '  $("#quote-meta").textContent=c.verified?"Текст совпадает с документом.":"Пока без проверенной цитаты — смотрите исходный документ.";',
            '  $("#quote-meta").textContent=c.verified?"Фрагмент найден в тексте события. Полный документ — по ссылке ниже, если есть.":"Пока без проверенной цитаты — смотрите исходный документ.";',
        ),
    ]
    for old, new in reps:
        if old not in text:
            raise SystemExit(f"ui block not found:\n{old[:90]!r}")
        text = text.replace(old, new, 1)
    p.write_text(text, encoding="utf-8")
    print("ui hardened")


if __name__ == "__main__":
    patch_pulse()
    patch_ui()
