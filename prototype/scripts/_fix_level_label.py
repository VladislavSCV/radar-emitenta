from pathlib import Path

p = Path(__file__).resolve().parents[1] / "ui" / "index.html"
text = p.read_text(encoding="utf-8")
text2 = text.replace(
    'var LEVEL={red:"Срочно",yellow:"Внимание",info:"К сведению"};',
    'var LEVEL={red:"Важно",yellow:"Внимание",info:"К сведению"};',
)
if text == text2:
    print("already ok or pattern missing")
else:
    p.write_text(text2, encoding="utf-8")
    print("fixed LEVEL label")
