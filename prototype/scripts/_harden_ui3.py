from pathlib import Path

p = Path(__file__).resolve().parents[1] / "ui" / "index.html"
text = p.read_text(encoding="utf-8")

# 1) assistant callout — find by markers
a = text.find("<b>Оставайтесь")
b = text.find('id="ask"')
if a < 0 or b < 0:
    raise SystemExit(f"callout markers missing {a} {b}")
# replace from <b>Оставайтесь ... through button label
end = text.find("</button>", b) + len("</button>")
chunk = text[a:end]
new_chunk = (
    "<b>Следующий шаг</b>\n"
    '        <p class="muted" style="margin:0 0 10px">Бумага и портфель — в Т‑Инвестициях. '
    "Готовый вопрос на демо уходит в Алису (вместо чата банка). Торговых советов нет.</p>\n"
    '        <div class="actions">\n'
    '          <button class="btn main" id="ask" type="button">Задать вопрос</button>'
)
# Keep structure: need to include the preceding part of callout carefully
# Actually chunk starts at <b>… so replace that portion only if actions div is in chunk
if 'id="ask"' not in chunk:
    raise SystemExit("ask not in chunk")
# Rebuild: find start of callout content after <div class="callout">
text = text[:a] + new_chunk + text[end:]

# 2) fake static comments → dynamic container
start = text.find('<div class="comments">')
end = text.find("</div>\n    </main>", start)
if start < 0:
    # maybe already patched
    if 'id="thread-comments"' not in text:
        raise SystemExit("comments block missing")
else:
    # find closing of comments section - next sibling is aside, so comments ends before </main>
    # safer: replace known h3 block
    old_h = "<h3>Комментарии</h3>"
    if old_h in text:
        text = text.replace(old_h, "<h3>Комментарии в общем треде</h3>", 1)
    # remove two static .comment blocks if present
    while True:
        c0 = text.find('<div class="comment">')
        # only remove those inside comments before aside - stop if after thread-comments we already dynamic
        if c0 < 0:
            break
        # skip if we're past side
        side = text.find('<aside class="side">')
        if side > 0 and c0 > side:
            break
        c1 = text.find("</div>", c0)
        # bubble closes, then comment closes - find matching by searching two closes after bubble
        # crude: remove from <div class="comment"> through its closing </div> after bubble
        # find end of this comment div: after </div></div> pattern
        end_c = text.find("</div></div>", c0)
        if end_c < 0:
            # multiline
            end_c = text.find("</div>\n      </div>", c0)
            if end_c < 0:
                break
            end_c = text.find("</div>", end_c + 1) + len("</div>")
            text = text[:c0] + text[end_c:]
        else:
            end_c = end_c + len("</div></div>")
            text = text[:c0] + text[end_c:]
    text = text.replace('<div class="comments">', '<div class="comments" id="thread-comments">', 1)

# 3) replace "Ещё от автора" card
m = text.find("<b>Ещё от автора</b>")
if m > 0:
    # replace until next </div> of that card - find three <a class="more"> then </div>
    card_end = text.find("</div>", text.find('class="more"', m + 1))
    # better: from <b>Ещё to before next <div class="card"> for Мои сигналы
    n = text.find("<b>Мои сигналы</b>", m)
    # walk back to start of card
    card_start = text.rfind('<div class="card">', 0, m)
    # end before Мои сигналы card
    card_end = text.rfind('<div class="card">', 0, n)
    # Actually structure: card with Ещё ... </div> then card with Мои
    next_card = text.find('<div class="card">', m)
    text = (
        text[:card_start]
        + '<div class="card">\n'
        "        <b>Как это устроено</b>\n"
        '        <p class="sub" style="margin:8px 0 0">Событие → цитата → проверка кодом → персональный верх → общий тред. Push на демо эмулирован.</p>\n'
        "      </div>\n"
        + text[next_card:]
    )

# 4) JS one-liners
subs = [
    (
        '$("#what").textContent="Простыми словами — что случилось. Ниже цитата из документа и куда нажать дальше.";',
        '$("#what").textContent=c.what_happened||c.headline||"—";',
    ),
    (
        '$("#quote-meta").textContent=c.verified?"Текст совпадает с документом.":"Цитату не подтвердили.";',
        '$("#quote-meta").textContent=c.verified?"Фрагмент найден в тексте события. Полный документ — по ссылке ниже, если есть.":"Пока без проверенной цитаты — смотрите исходный документ.";',
    ),
    ("<span>💬 2</span>", "<span>💬 тред</span>"),
    (
        'ms.total!=null?{k:"Сигналов в журнале",v:String(ms.total)}:null,',
        'ms.total!=null?{k:"Сигналов в демо-журнале",v:String(ms.total)}:null,',
    ),
    (
        'ms.accepted!=null?{k:"Подтверждены / полезны",v:String(ms.accepted)}:null,',
        'ms.accepted!=null?{k:"С проверенной цитатой",v:String(ms.accepted)}:null,',
    ),
]
for old, new in subs:
    if old in text:
        text = text.replace(old, new, 1)
    else:
        print("skip missing:", old[:60])

# unknown filter
old_u = """  fillList("#unknown", (c.unknown||[]).filter(function(u){
    return String(u).indexOf("модель")===-1 && String(u).indexOf("API")===-1 && String(u).indexOf("песочниц")===-1;
  }).slice(0,4));
"""
if old_u in text:
    text = text.replace(old_u, '  fillList("#unknown", (c.unknown||[]).slice(0,4));\n', 1)
else:
    print("unknown filter already different")

# thread paint
marker = '$("#thread-sub").textContent='
idx = text.find(marker)
if idx < 0:
    raise SystemExit("thread-sub paint missing")
# replace until thread-privacy line done
end_m = text.find("$(\"#thread-privacy\")", idx)
end_line = text.find("\n", text.find(";", end_m))
old_block = text[idx:end_line + 1]
new_block = """$("#thread-sub").textContent=th.subtitle||"Верх поста персональный. Низ — общий.";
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
text = text[:idx] + new_block + text[end_line + 1 :]

p.write_text(text, encoding="utf-8")
print("ui3 patched")
# sanity
for needle in ["Задать вопрос", "thread-comments", "Как это устроено", "what_happened", "Алису"]:
    print(needle, needle in p.read_text(encoding="utf-8"))
