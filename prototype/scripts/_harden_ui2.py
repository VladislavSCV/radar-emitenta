from pathlib import Path

p = Path(__file__).resolve().parents[1] / "ui" / "index.html"
text = p.read_text(encoding="utf-8")

reps = [
    (
        """      <div class=\"callout\">
        <b>Оставайтесь в Т‑Инвестициях</b>
        <p class=\"muted\" style=\"margin:0 0 10px\">Бумага, портфель и ассистент банка — в один клик. Вопрос для нейронки уже готов; торговых советов мы не даём.</p>
        <div class=\"actions\">
          <button class=\"btn main\" id=\"ask\" type=\"button\">Спросить ассистента</button>
""",
        """      <div class=\"callout\">
        <b>Следующий шаг</b>
        <p class=\"muted\" style=\"margin:0 0 10px\">Бумага и портфель — в Т‑Инвестициях. Готовый вопрос на демо уходит в Алису (вместо чата банка). Торговых советов нет.</p>
        <div class=\"actions\">
          <button class=\"btn main\" id=\"ask\" type=\"button\">Задать вопрос</button>
""",
    ),
    (
        """      <div class=\"comments\">
        <h3>Комментарии</h3>
        <div class=\"cinput\"><div class=\"ava\" style=\"width:32px;height:32px;font-size:12px\">В</div><input placeholder=\"Ваш комментарий…\" disabled></div>
        <div class=\"comment\"><div class=\"ava\" style=\"width:28px;height:28px;font-size:11px\">И</div><div class=\"bubble\"><b>Инвестор_ВДО</b>Наконец ссылка на бумагу прямо в посте — сразу открыл график.</div></div>
        <div class=\"comment\"><div class=\"ava\" style=\"width:28px;height:28px;font-size:11px\">Н</div><div class=\"bubble\"><b>hold_bonds</b>Пуш короткий, а детали в Пульсе. Ассистенту кинул готовый вопрос — удобно.</div></div>
      </div>
""",
        """      <div class=\"comments\" id=\"thread-comments\">
        <h3>Комментарии в общем треде</h3>
        <div class=\"cinput\"><div class=\"ava\" style=\"width:32px;height:32px;font-size:12px\">В</div><input placeholder=\"Ваш комментарий…\" disabled></div>
      </div>
""",
    ),
    (
        """      <div class=\"card\">
        <b>Ещё от автора</b>
        <a class=\"more\" href=\"#\"><span>сегодня</span>Как мы проверяем цитату из документа</a>
        <a class=\"more\" href=\"#\"><span>вчера</span>Что делать, если задержали купон</a>
        <a class=\"more\" href=\"#\"><span>27.11</span>Зачем смотреть несколько выпусков одного эмитента</a>
      </div>
""",
        """      <div class=\"card\">
        <b>Как это устроено</b>
        <p class=\"sub\" style=\"margin:8px 0 0\">Событие → цитата → проверка кодом → персональный верх → общий тред. Push на демо эмулирован.</p>
      </div>
""",
    ),
]

for old, new in reps:
    if old not in text:
        raise SystemExit("block missing:\n" + old[:120])
    text = text.replace(old, new, 1)

# JS patches — line by line safe
text = text.replace(
    '$("#what").textContent="Простыми словами — что случилось. Ниже цитата из документа и куда нажать дальше.";',
    '$("#what").textContent=c.what_happened||c.headline||"—";',
)
text = text.replace(
    '$("#quote-meta").textContent=c.verified?"Текст совпадает с документом.":"Цитату не подтвердили.";',
    '$("#quote-meta").textContent=c.verified?"Фрагмент найден в тексте события. Полный документ — по ссылке ниже, если есть.":"Пока без проверенной цитаты — смотрите исходный документ.";',
)
text = text.replace(
    """  fillList("#unknown", (c.unknown||[]).filter(function(u){
    return String(u).indexOf("модель")===-1 && String(u).indexOf("API")===-1 && String(u).indexOf("песочниц")===-1;
  }).slice(0,4));
""",
    '  fillList("#unknown", (c.unknown||[]).slice(0,4));\n',
)
text = text.replace(
    """  fillFacts("#my-signals",[
    ms.total!=null?{k:"Сигналов в журнале",v:String(ms.total)}:null,
    ms.accepted!=null?{k:"Подтверждены / полезны",v:String(ms.accepted)}:null,
""",
    """  fillFacts("#my-signals",[
    ms.total!=null?{k:"Сигналов в демо-журнале",v:String(ms.total)}:null,
    ms.accepted!=null?{k:"С проверенной цитатой",v:String(ms.accepted)}:null,
""",
)

old_th = """  $("#thread-sub").textContent=th.subtitle||"Персональный верх поста у каждого свой, обсуждение общее.";
  var rx=th.reactions||{};
  $("#thread-meta").textContent=(th.holders_in_thread?("В треде ~"+th.holders_in_thread+" держателей · "):"")
    +(rx.useful!=null?("полезно "+rx.useful+" · "):"")
    +(rx.watching!=null?("следят "+rx.watching+" · "):"")
    +(rx.questions!=null?("вопросов "+rx.questions):"");
  $("#thread-privacy").textContent=th.privacy||"Позиции и суммы не показываются автоматически.";
"""
new_th = """  $("#thread-sub").textContent=th.subtitle||"Верх поста персональный. Низ — общий.";
  $("#thread-meta").textContent=th.comments_hint||(th.demo?"Демо-тред по типу события.":"");
  $("#thread-privacy").textContent=th.privacy||"Позиции и суммы не показываются автоматически.";
  var tc=$("#thread-comments");
  if(tc){
    tc.querySelectorAll(".comment").forEach(function(n){n.remove()});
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
"""
if old_th not in text:
    raise SystemExit("thread paint missing")
text = text.replace(old_th, new_th, 1)

# social fake count
text = text.replace("<span>💬 2</span>", "<span>💬 тред</span>")

p.write_text(text, encoding="utf-8")
print("ui2 ok")
