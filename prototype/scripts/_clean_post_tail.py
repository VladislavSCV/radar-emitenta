"""Clean nonsense after agent block + favorites-aware agent copy."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def patch_pulse() -> None:
    p = ROOT / "src" / "radar" / "pulse.py"
    text = p.read_text(encoding="utf-8")

    old = '''def build_agent_assessment(card: Card) -> dict[str, Any]:
    watch = _EVENT_HOLDER_WATCH.get(card.event_type or "", "новые раскрытия и реакцию по бумаге")
    snap = card.holder_position or holder_snapshot(card)
    share = snap.get("portfolio_share_pct", 0)
    concentration = snap.get("concentration", "умеренная")
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        first_step = "Сначала агент открыл бы бумагу и проверил, есть ли новая дата выплаты или новое сообщение эмитента."
        next_step = "Если новой даты выплаты нет, агент бы не наращивал позицию и ждал следующего официального сообщения."
        scenarios = [
            f"Осторожный режим: при доле {share}% агент бы сначала снял неопределённость и не наращивал позицию.",
            "Базовый режим: дождаться следующего подтверждённого раскрытия и повторно оценить выплату.",
            "Режим наблюдения: вернуться к бумаге, когда эмитент назовёт новую дату или исполнит обязательство.",
        ]
'''
    new = '''def build_agent_assessment(card: Card) -> dict[str, Any]:
    watch = _EVENT_HOLDER_WATCH.get(card.event_type or "", "новые раскрытия и реакцию по бумаге")
    snap = card.holder_position or holder_snapshot(card)
    share = snap.get("portfolio_share_pct", 0)
    concentration = snap.get("concentration", "умеренная")
    fav_only = bool(snap.get("in_favorites") and not snap.get("in_portfolio") and not snap.get("demo"))
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        first_step = "Сначала агент открыл бы бумагу и проверил, есть ли новая дата выплаты или новое сообщение эмитента."
        next_step = (
            "Если новой даты нет, агент бы оставил бумагу под наблюдением и ждал следующего официального сообщения."
            if fav_only else
            "Если новой даты выплаты нет, агент бы не наращивал позицию и ждал следующего официального сообщения."
        )
        if fav_only:
            scenarios = [
                "Осторожный режим: сначала снять неопределённость — новая дата выплаты или молчание эмитента.",
                "Базовый режим: дождаться следующего официального раскрытия и только потом решать, нужна ли позиция.",
                "Режим наблюдения: вернуться к бумаге, когда эмитент назовёт новую дату или исполнит обязательство.",
            ]
        else:
            scenarios = [
                f"Осторожный режим: при доле {share}% агент бы сначала снял неопределённость и не наращивал позицию.",
                "Базовый режим: дождаться следующего подтверждённого раскрытия и повторно оценить выплату.",
                "Режим наблюдения: вернуться к бумаге, когда эмитент назовёт новую дату или исполнит обязательство.",
            ]
'''
    if old not in text:
        raise SystemExit("agent assessment block not found")
    text = text.replace(old, new, 1)

    old2 = '''        "position_context": (
            f"Для этой бумаги доля в портфеле ≈ {share}% — концентрация {concentration}."
        ),
'''
    new2 = '''        "position_context": (
            "Бумага в Избранном, позиции в выгрузке сейчас нет — агент смотрит на факт и следующие раскрытия."
            if fav_only else
            f"Для этой бумаги доля в портфеле ≈ {share}% — концентрация {concentration}."
        ),
'''
    if old2 not in text:
        raise SystemExit("position_context not found")
    text = text.replace(old2, new2, 1)

    # quieter motivators — less repeat of agent
    old3 = '''def build_motivators(card: Card) -> list[str]:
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
'''
    new3 = '''def build_motivators(card: Card) -> list[str]:
    """Короткие сподвижки — без повтора блока агента."""
    return [
        "Откройте бумагу в Т‑Инвестициях и сверьте дату выплаты.",
        "Если остались вопросы — задайте готовый вопрос ниже.",
    ]
'''
    if old3 not in text:
        raise SystemExit("motivators not found")
    text = text.replace(old3, new3, 1)

    p.write_text(text, encoding="utf-8")
    print("pulse cleaned")


def patch_ui() -> None:
    p = ROOT / "ui" / "index.html"
    text = p.read_text(encoding="utf-8")

    # Remove redundant "Зачем смотреть" section from HTML (kept motivators can move under links lightly)
    old_sec = '''      <div class="section">
        <h2>Зачем смотреть</h2>
        <p id="why">—</p>
        <ul class="list mot" id="motivators"></ul>
      </div>
'''
    if old_sec in text:
        text = text.replace(old_sec, "", 1)

    # Soften Alice callout
    text = text.replace(
        "Бумага и портфель — в Т‑Инвестициях. Готовый вопрос на демо уходит в Алису (вместо чата банка). Торговых советов нет.",
        "Откройте бумагу или задайте готовый вопрос. Торговых советов нет.",
    )

    # Fix holder facts + for_you meta + agent paint + drop signal_story under agent + drop duplicate comments
    old_paint = '''  var fy=c.for_you||c.position_text||"";
  $("#for-you").textContent=fy||"Позицию по бумаге в проде подставит банк из портфеля.";
  var hp=c.holder_position||{};
  var htb=$("#holder-facts").querySelector("tbody");htb.textContent="";
  [
    hp.qty!=null?{k:"В портфеле (демо)",v:hp.qty+" шт"}:null,
    hp.notional_rub!=null?{k:"Номинал позиции",v:String(hp.notional_rub)+" ₽"}:null,
    hp.portfolio_share_pct!=null?{k:"Доля в портфеле",v:String(hp.portfolio_share_pct)+"%"}:null,
    hp.next_coupon_rub!=null?{k:"Ближайший купон по позиции",v:"≈ "+hp.next_coupon_rub+" ₽"}:null
  ].filter(Boolean).forEach(function(f){
    var tr=document.createElement("tr");
    var th=document.createElement("th");th.textContent=f.k;
    var td=document.createElement("td");td.textContent=f.v;
    tr.appendChild(th);tr.appendChild(td);htb.appendChild(tr);
  });
  $("#for-you-meta").textContent=c.for_you_source==="llm"
    ?"Текст собрала модель по проверенным фактам и цифрам позиции."
    :"Цифры по позиции — расчёт; текст — по правилам (модель недоступна).";
  var aa=c.agent_assessment||{};
  $("#agent-summary").textContent=aa.summary||"Не ИИР: это сценарий того, как агент сам бы разбирал ситуацию по бумаге.";
  fillFacts("#agent-facts",[
    aa.badge?{k:"Уровень",v:aa.badge}:null,
    aa.confidence?{k:"Уверенность в факте",v:aa.confidence}:null,
    aa.position_context?{k:"Контекст позиции",v:aa.position_context}:null,
    aa.first_step?{k:"Первый шаг агента",v:aa.first_step}:null,
    aa.next_step?{k:"Следующий шаг",v:aa.next_step}:null,
    aa.watchlist?{k:"Что агент оставил бы под наблюдением",v:aa.watchlist}:null,
    (aa.unknowns&&aa.unknowns[0])?{k:"Что пока неясно",v:aa.unknowns.join("; ")}:null
  ].filter(Boolean));
  fillList("#agent-scenarios", aa.scenarios||[]);
  fillList("#signal-story", aa.why||c.signal_story||[]);
'''
    new_paint = '''  var fy=c.for_you||c.position_text||"";
  $("#for-you").textContent=fy||"Позицию по бумаге в проде подставит банк из портфеля.";
  var hp=c.holder_position||{};
  var htb=$("#holder-facts").querySelector("tbody");htb.textContent="";
  var holderRows=[];
  if(hp.in_portfolio){
    if(hp.qty!=null) holderRows.push({k:"В портфеле",v:hp.qty+" шт"});
    if(hp.notional_rub!=null) holderRows.push({k:"Стоимость / номинал",v:String(hp.notional_rub)+" ₽"});
    if(hp.portfolio_share_pct!=null) holderRows.push({k:"Доля в портфеле",v:String(hp.portfolio_share_pct)+"%"});
    if(hp.next_coupon_rub) holderRows.push({k:"Ближайший купон по позиции",v:"≈ "+hp.next_coupon_rub+" ₽"});
  } else if(hp.in_favorites){
    holderRows.push({k:"Статус",v:"В Избранном, позиции сейчас нет"});
  } else if(hp.demo){
    if(hp.qty!=null) holderRows.push({k:"В портфеле (демо)",v:hp.qty+" шт"});
    if(hp.notional_rub!=null) holderRows.push({k:"Номинал позиции",v:String(hp.notional_rub)+" ₽"});
    if(hp.portfolio_share_pct!=null) holderRows.push({k:"Доля в портфеле",v:String(hp.portfolio_share_pct)+"%"});
    if(hp.next_coupon_rub) holderRows.push({k:"Ближайший купон по позиции",v:"≈ "+hp.next_coupon_rub+" ₽"});
  }
  holderRows.forEach(function(f){
    var tr=document.createElement("tr");
    var th=document.createElement("th");th.textContent=f.k;
    var td=document.createElement("td");td.textContent=f.v;
    tr.appendChild(th);tr.appendChild(td);htb.appendChild(tr);
  });
  $("#for-you-meta").textContent=hp.in_favorites&&!hp.in_portfolio
    ?"Радар следит по Избранному — даже без позиции."
    :(c.for_you_source==="llm"
      ?"Текст по проверенным фактам и цифрам позиции."
      :"Цифры по позиции — расчёт.");
  var aa=c.agent_assessment||{};
  $("#agent-summary").textContent=aa.summary||"Не ИИР: как агент сам бы разбирал ситуацию по бумаге.";
  fillFacts("#agent-facts",[
    aa.first_step?{k:"Сначала",v:aa.first_step}:null,
    aa.next_step?{k:"Потом",v:aa.next_step}:null,
    aa.watchlist?{k:"Под наблюдением",v:aa.watchlist}:null,
    aa.position_context?{k:"Контекст",v:aa.position_context}:null,
    (aa.unknowns&&aa.unknowns[0])?{k:"Пока неясно",v:aa.unknowns.join("; ")}:null
  ].filter(Boolean));
  fillList("#agent-scenarios", aa.scenarios||[]);
  var ss=$("#signal-story"); if(ss) ss.textContent="";
'''
    if old_paint not in text:
        raise SystemExit("paint for_you/agent block not found")
    text = text.replace(old_paint, new_paint, 1)

    # remove why/motivators paint if section gone
    text = text.replace(
        '$("#why").textContent=(c.impact&&c.impact.text)||"Имеет смысл хотя бы глянуть бумагу в приложении.";',
        'if($("#why")) $("#why").textContent=(c.impact&&c.impact.text)||"";',
    )
    text = text.replace(
        '  fillList("#motivators", c.post_motivators||[]);\n',
        '  if($("#motivators")) fillList("#motivators", c.post_motivators||[]);\n',
    )

    # kill duplicate dyn-comment append
    dup = '''  var comments=$("#post .comments"); 
  comments.querySelectorAll(".dyn-comment").forEach(function(n){n.remove()});
  (th.comments||[]).forEach(function(text, i){
    var row=document.createElement("div");row.className="comment dyn-comment";
    var ava=document.createElement("div");ava.className="ava";ava.style.width="28px";ava.style.height="28px";ava.style.fontSize="11px";ava.textContent=i===0?"Д":"О";
    var bubble=document.createElement("div");bubble.className="bubble";
    var bold=document.createElement("b");bold.textContent=i===0?"держатель_MGKL":"oblig_man";
    bubble.appendChild(bold);bubble.appendChild(document.createTextNode(text));
    row.appendChild(ava);row.appendChild(bubble);comments.appendChild(row);
  });
'''
    if dup in text:
        text = text.replace(dup, "", 1)
        print("removed duplicate comments")
    else:
        # try looser
        if "держатель_MGKL" in text:
            i = text.find("держатель_MGKL")
            print("dup nearby", repr(text[i-200:i+200]))
            raise SystemExit("dup comments pattern mismatch")

    # don't repeat what_happened in both lead and what — hide redundant what if same
    text = text.replace(
        '$("#what").textContent=c.what_happened||c.headline||"—";',
        'var wh=c.what_happened||c.headline||"—"; $("#what").textContent=wh; var whatSec=$("#what").closest(".section"); if(whatSec && (c.headline||"")===wh){/* keep quote section */}',
    )

    p.write_text(text, encoding="utf-8")
    print("ui cleaned")


if __name__ == "__main__":
    patch_pulse()
    patch_ui()
