from pathlib import Path

p = Path(__file__).resolve().parents[2] / "project.md"
text = p.read_text(encoding="utf-8")

marker = "## Ближайшие шаги"
insert = """## Статус MVP на сейчас [факт]
- Источник событий в демо: живые `GetBondEvents` песочницы T-Invest (не парсинг e-disclosure).
- Для показа собраны 3 кейса: МГКЛ (просрочка/офертное основание), Урожай (неисполнение), СибСульфур (неисполнение).
- В карточке есть: персональный блок «для вас», «как бы поступил агент» (3 сценария), «почему этому можно верить», «мои сигналы», общий тред события и follow-up вопросы к ассистенту.
- Публичное демо: https://vladislavscv.github.io/radar-emitenta-demo/
- Текст демо-видео: `prototype/docs/demo_video_script.md`
- Кейсы для жюри: `prototype/docs/jury_cases.md`
- Промежуточный статус: `prototype/docs/interim_status.md`

Как закрываем жёсткие дыры [решено]:
- measurable impact → кастдев-цитаты + ретро n=6 + журнал «Мои сигналы»
- персонализация → доля портфеля/концентрация в демо; в проде подставляет банк
- превосходство над ассистентом банка → проактивность + приоритет + проверенная цитата + персональный контекст без запроса
- кастдевы → добираем до 5–8

"""

if "## Статус MVP на сейчас" not in text:
    if marker not in text:
        text = text.rstrip() + "\n\n" + insert
    else:
        text = text.replace(marker, insert + marker, 1)
    p.write_text(text, encoding="utf-8")
    print("project.md updated")
else:
    print("project.md already has status block")
