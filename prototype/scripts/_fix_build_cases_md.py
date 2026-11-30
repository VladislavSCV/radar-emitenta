"""Stop auto-overwrite of curated jury_cases.md with weak dumps."""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "scripts" / "build_jury_demo.py"
text = p.read_text(encoding="utf-8")
# find write of jury_cases
if "jury_cases.md" not in text:
    raise SystemExit("no jury_cases in build")
# soft: write to jury_cases_auto.md instead
text2 = text.replace('ROOT / "docs" / "jury_cases.md"', 'ROOT / "docs" / "jury_cases_auto.md"')
text2 = text2.replace("cases\": str(cases)", "cases_auto\": str(cases)")
if text2 == text:
    # try other patterns
    text2 = text.replace('"jury_cases.md"', '"jury_cases_auto.md"')
p.write_text(text2, encoding="utf-8")
print("build writes jury_cases_auto.md now")
