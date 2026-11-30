from pathlib import Path
text = Path(__file__).resolve().parents[1].joinpath("ui/index.html").read_text(encoding="utf-8")
checks = [
    "what_happened",
    "Простыми словами",
    "Текст совпадает с документом",
    "Фрагмент найден",
    "Сигналов в демо-журнале",
    "Подтверждены / полезны",
    "С проверенной цитатой",
    "Как это устроено",
    "Ещё от автора",
    "holders_in_thread",
    "песочниц",
    "fillList(\"#unknown\"",
    "Держатель",
    "💬 тред",
    "💬 2",
]
for s in checks:
    print(("OK" if s in text else "--"), s)
# show unknown fill
i = text.find('fillList("#unknown"')
print(repr(text[i:i+220]))
i = text.find("$(\"#thread-sub\")")
print("thread", repr(text[i:i+350]))
i = text.find("Как это")
print("side", repr(text[i-40:i+120]) if i>=0 else "no")
