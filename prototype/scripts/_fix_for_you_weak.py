from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "radar" / "pulse.py"
text = p.read_text(encoding="utf-8")
old = '''    weak = (
        not llm_text
        or len(llm_text) < 80
        or not llm_text.rstrip().endswith((".", "!", "?"))
        or "демо-портфел" not in llm_text.lower() and "позици" not in llm_text.lower() and "шт" not in llm_text.lower()
    )
'''
new = '''    ends_ok = llm_text.rstrip().endswith((".", "!", "?")) if llm_text else False
    has_pos = any(w in (llm_text or "").lower() for w in ("шт", "позици", "портфел", "купон"))
    # обрезанные LLM-тексты часто заканчиваются на «:» / без точки / рвутся на полуслове
    weak = (not llm_text) or (len(llm_text) < 120) or (not ends_ok) or (not has_pos) or llm_text.rstrip().endswith((":", ";", ","))
'''
if old not in text:
    raise SystemExit("weak check not found")
p.write_text(text.replace(old, new, 1), encoding="utf-8")
print("weak check tightened")
