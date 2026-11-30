from pathlib import Path

p = Path(__file__).resolve().parents[1] / "ui" / "index.html"
text = p.read_text(encoding="utf-8")

old = """      <div class="callout">
        <b id="thread-title">Общее обсуждение события</b>
        <p class="muted" id="thread-sub">—</p>
        <p class="muted" id="thread-privacy" style="margin:0">—</p>
      </div>"""
new = """      <div class="callout">
        <b id="thread-title">Общее обсуждение события</b>
        <p class="muted" id="thread-sub">—</p>
        <p class="muted" id="thread-meta">—</p>
        <p class="muted" id="thread-privacy" style="margin:0">—</p>
      </div>"""
if old not in text:
    raise SystemExit("thread block not found")
text = text.replace(old, new, 1)

old2 = """  var th=c.event_thread||{};
  $("#thread-title").textContent=th.title||"Общее обсуждение события";
  $("#thread-sub").textContent=th.subtitle||"Персональный верх поста у каждого свой, обсуждение общее.";
  $("#thread-privacy").textContent=th.privacy||"Позиции и суммы не показываются автоматически.";
"""
new2 = """  var th=c.event_thread||{};
  $("#thread-title").textContent=th.title||"Общее обсуждение события";
  $("#thread-sub").textContent=th.subtitle||"Персональный верх поста у каждого свой, обсуждение общее.";
  var rx=th.reactions||{};
  $("#thread-meta").textContent=(th.holders_in_thread?("В треде ~"+th.holders_in_thread+" держателей · "):"")
    +(rx.useful!=null?("полезно "+rx.useful+" · "):"")
    +(rx.watching!=null?("следят "+rx.watching+" · "):"")
    +(rx.questions!=null?("вопросов "+rx.questions):"");
  $("#thread-privacy").textContent=th.privacy||"Позиции и суммы не показываются автоматически.";
"""
if old2 not in text:
    raise SystemExit("thread paint not found")
text = text.replace(old2, new2, 1)

# better my signals packaging
old3 = """  var ms=mySignalsSummary();
  fillFacts("#my-signals",[
    ms.total!=null?{k:"Сигналов за период",v:String(ms.total)}:null,
    ms.accepted!=null?{k:"Подтверждены кодом",v:String(ms.accepted)}:null,
    ms.red!=null?{k:"Красных",v:String(ms.red)}:null,
    ms.yellow!=null?{k:"Жёлтых",v:String(ms.yellow)}:null,
    ms.false_alarms!=null?{k:"Ложных тревог",v:String(ms.false_alarms)}:null
  ].filter(Boolean));
  $("#my-signals-note").textContent=ms.quality||"История сигналов появится здесь.";
"""
new3 = """  var ms=(c.my_signals&&c.my_signals.total!=null)?c.my_signals:mySignalsSummary();
  fillFacts("#my-signals",[
    ms.total!=null?{k:"Сигналов в журнале",v:String(ms.total)}:null,
    ms.accepted!=null?{k:"Подтверждены / полезны",v:String(ms.accepted)}:null,
    ms.red!=null?{k:"Красных",v:String(ms.red)}:null,
    ms.yellow!=null?{k:"Жёлтых",v:String(ms.yellow)}:null,
    ms.false_alarms!=null?{k:"Ложных тревог",v:String(ms.false_alarms)}:null
  ].filter(Boolean));
  $("#my-signals-note").textContent=(ms.quality||"")+(ms.note?(" "+ms.note):"");
"""
if old3 not in text:
    raise SystemExit("my signals paint not found")
text = text.replace(old3, new3, 1)

# picker for multiple cases if present
if 'id="case-picker"' not in text:
    text = text.replace(
        '<div class="flow"><b>Сценарий:</b> пуш по бумаге из Избранного → пост с фактами и следующим шагом</div>',
        '<div class="flow"><b>Сценарий:</b> пуш по бумаге из Избранного → пост с фактами и следующим шагом</div>\n<div class="picker" id="case-picker"></div>',
        1,
    )
    # if flow line different, inject before push stage
    if 'id="case-picker"' not in text:
        text = text.replace(
            '<section class="screen on" id="screen-push">',
            '<div class="picker" id="case-picker"></div>\n<section class="screen on" id="screen-push">',
            1,
        )

old4 = """  cur=0;paintPush();paintPost();
  $("#push-card").onclick=function(){paintPost();show("screen-post")};
"""
new4 = """  cur=0;
  var picker=$("#case-picker");
  if(picker){
    picker.textContent="";
    var list=pickList();
    if(list.length>1){
      picker.classList.add("show");
      list.forEach(function(c,i){
        var b=document.createElement("button");
        b.type="button";
        b.textContent=(c.ticker||c.instrument_name||("кейс "+(i+1)));
        if(i===cur)b.classList.add("on");
        b.onclick=function(){
          cur=i;
          picker.querySelectorAll("button").forEach(function(x){x.classList.remove("on")});
          b.classList.add("on");
          paintPush();paintPost();show("screen-push");
        };
        picker.appendChild(b);
      });
    } else {
      picker.classList.remove("show");
    }
  }
  paintPush();paintPost();
  $("#push-card").onclick=function(){paintPost();show("screen-post")};
"""
if old4 not in text:
    raise SystemExit("boot paint not found")
text = text.replace(old4, new4, 1)

p.write_text(text, encoding="utf-8")
print("patched ui")
