"""Pack UI for public demo + QR PNG for the presentation."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public_demo"
QR_PATH = ROOT / "docs" / "qr_demo.png"


def main(url: str) -> int:
    ui = ROOT / "ui"
    if not (ui / "index.html").exists() or not (ui / "cards.json").exists():
        print("Need ui/index.html and ui/cards.json", file=sys.stderr)
        return 1
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    shutil.copy2(ui / "index.html", OUT / "index.html")
    shutil.copy2(ui / "cards.json", OUT / "cards.json")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    meta = {
        "url": url,
        "title": "Радар эмитента — демо для жюри",
        "note": "Статический UI по живому прогону конвейера. Не инвестрекомендация.",
    }
    (OUT / "demo.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    try:
        import qrcode
    except ImportError:
        print("pip install qrcode[pil]", file=sys.stderr)
        return 1
    img = qrcode.make(url)
    QR_PATH.parent.mkdir(parents=True, exist_ok=True)
    img.save(QR_PATH)
    print(json.dumps({"public_dir": str(OUT), "qr": str(QR_PATH), "url": url}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "https://radar-emitenta.surge.sh"
    raise SystemExit(main(target))
