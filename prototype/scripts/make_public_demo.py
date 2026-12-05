"""Pack UI for public demo + QR PNG for the presentation."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public_demo"
QR_PATH = ROOT / "docs" / "qr_demo.png"
QR_LEARN_PATH = ROOT / "docs" / "qr_learn.png"


def main(url: str) -> int:
    ui = ROOT / "ui"
    needed = ("index.html", "cards.json", "learn.html", "favorites_list.json", "favorites_pulse.json")
    optional = ("build_meta.json",)
    for name in needed:
        if not (ui / name).exists():
            print(f"Need ui/{name}", file=sys.stderr)
            return 1
    OUT.mkdir(parents=True, exist_ok=True)
    # не трогаем OUT/.git — иначе следующий push уйдёт в родительский репозиторий
    for name in needed:
        shutil.copy2(ui / name, OUT / name)
    for name in optional:
        src = ui / name
        if src.exists():
            shutil.copy2(src, OUT / name)
    # защита: в public_demo не должно быть .env / токенов
    for bad in (".env", ".env.local"):
        p = OUT / bad
        if p.exists():
            p.unlink()
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    base = url.rstrip("/")
    learn_url = f"{base}/learn.html"
    build_meta = {}
    bm = ui / "build_meta.json"
    if bm.exists():
        try:
            build_meta = json.loads(bm.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            build_meta = {}
    _psrc = build_meta.get("position_source")
    _pos_note = {
        "mcp": "Позиции и избранное — снимок MCP (реальный счёт; REST только если MCP не ответил).",
        "rest": "Позиции и избранное — снимок REST-портфеля.",
        "demo": "Позиции и избранное — демо-пример портфеля (не реальный счёт).",
    }.get(_psrc, "Позиции и избранное не подключены.")
    meta = {
        "url": base + "/",
        "learn": learn_url,
        "demo_guided": base + "/index.html?demo=1",
        "title": "Радар эмитента — демо для жюри",
        "note": "Статика без токена. " + _pos_note + " События — снимок источника событий. Пуш и тред — макет. Не ИИР.",
        "mcp_in_demo_path": bool(build_meta.get("mcp_in_demo_path")),
        "position_source": build_meta.get("position_source"),
        "build": {
            "built_at_utc": build_meta.get("built_at_utc"),
            "events_api": build_meta.get("events_api"),
            "events_host": build_meta.get("events_host"),
            "favorites_bonds": build_meta.get("favorites_bonds"),
            "cards": build_meta.get("cards"),
        },
    }
    (OUT / "demo.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    try:
        import qrcode
    except ImportError:
        print("pip install qrcode[pil]", file=sys.stderr)
        return 1
    QR_PATH.parent.mkdir(parents=True, exist_ok=True)
    qrcode.make(learn_url).save(QR_LEARN_PATH)
    qrcode.make(base + "/").save(QR_PATH)
    print(
        json.dumps(
            {
                "public_dir": str(OUT),
                "qr_learn": str(QR_LEARN_PATH),
                "qr_demo": str(QR_PATH),
                "learn": learn_url,
                "url": base + "/",
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    target = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "https://vladislavscv.github.io/radar-emitenta-demo"
    )
    raise SystemExit(main(target))
