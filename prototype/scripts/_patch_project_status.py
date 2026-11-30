from pathlib import Path

p = Path(__file__).resolve().parents[2] / "project.md"
text = p.read_text(encoding="utf-8")
text = text.replace(
    "| Рядовая выплата купона и дефолт выглядят одинаково | Уровни: «Срочно / Внимание / К сведению» |",
    "| Рядовая выплата купона и дефолт выглядят одинаково | Уровни: «Важно / Внимание / К сведению» |",
)

start = text.find("## Статус MVP на сейчас")
end = text.find("## Ближайшие шаги")
plan = text.find("## План")
if start < 0:
    raise SystemExit("status missing")
# replace from status through plan section end (to EOF or next ## after plan content)
new = """## Статус MVP на сейчас [факт] (29.11)
- Источник в демо: живые `GetBondEvents` песочницы T-Invest.
- 3 кейса: МГКЛ / Урожай / СибСульфур (verified).
- Карточка: факт+цитата → для вас → как бы поступил агент → доверие → общий тред → вопросы.
- Публичное демо: https://vladislavscv.github.io/radar-emitenta-demo/
- Документы: `prototype/docs/demo_video_script.md`, `jury_cases.md`, `presentation_outline.md`, `interim_status.md`, `verdict.md`
- Кастдев: 1 из 5–8.
- Честный вердикт: `prototype/docs/verdict.md` — сильный mid/top-tier MVP, не «гарантированный топ-1».

Честно на защите [решено]:
- позиция — демо; push — эмуляция; тред — макет общего слоя
- measurable impact → на пилоте; сейчас кастдев + ретро n=6
- vs ассистент банка → мы проактивны + цитата кодом + персональный смысл без запроса

## Ближайшие шаги (сегодня)
**Ты:** демо-видео → преза в Claude Design → сдача промежуточной точки → ещё кастдевы.
**Код:** прототип для Stage 3 закрыт; дальше только точечные правки под запись.

## План
Stage 3: прототип+видео+преза → добивка кастдевов → финал 5.12.
"""
# cut from status to end of file after old plan, keep anything after plan if needed
# Find end: after "## План" block — take rest of file after old plan paragraph
if end < 0:
    text = text[:start] + new
else:
    # drop old status+steps+plan to EOF
    text = text[:start] + new + "\n"

p.write_text(text, encoding="utf-8")
print("project.md status updated")
