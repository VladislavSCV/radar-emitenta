from pathlib import Path
text = Path(__file__).resolve().parents[1].joinpath("ui/index.html").read_text(encoding="utf-8")
i = text.find('id="ask"')
print("ask", i)
print(repr(text[i-400:i+120]))
print("---")
for s in ["Оставайтесь", "Т‑Инвестициях", "Т-Инвестициях", "ассистент", "Инвестор", "Ещё от", "thread-comments"]:
    print(s, text.find(s))
