"""Поднять Postgres продукта и перенести уже накопленный журнал. Пароль не печатает."""
from __future__ import annotations

import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

ENV = ROOT / ".env"
DB_ENV = ROOT / "deploy" / "db.env"
SQLITE = ROOT / "data" / "radar.db"


def _upsert_env(text: str, key: str, value: str) -> str:
    lines = text.splitlines()
    out = []
    found = False
    for line in lines:
        if line.startswith(key + "="):
            out.append(f"{key}={value}")
            found = True
        else:
            out.append(line)
    if not found:
        if out and out[-1] != "":
            out.append("")
        out.append(f"{key}={value}")
    return "\n".join(out).rstrip() + "\n"


def ensure_password() -> None:
    current = ENV.read_text(encoding="utf-8") if ENV.is_file() else ""
    password = ""
    for line in current.splitlines():
        if line.startswith("RADAR_DB_PASSWORD=") and line.split("=", 1)[1].strip():
            password = line.split("=", 1)[1].strip().strip('"')
            break
    if not password:
        password = secrets.token_hex(16)
    url = f"postgresql://radar:{password}@127.0.0.1:5433/radar"
    ENV.write_text(
        _upsert_env(_upsert_env(current, "RADAR_DB_PASSWORD", password), "DATABASE_URL", url),
        encoding="utf-8",
    )
    DB_ENV.write_text(f"RADAR_DB_PASSWORD={password}\n", encoding="utf-8")


def main() -> int:
    ensure_password()
    subprocess.run(
        [
            "docker", "compose",
            "--env-file", str(DB_ENV),
            "-f", str(ROOT / "deploy" / "docker-compose.yml"),
            "up", "-d", "--wait",
        ],
        check=True,
    )
    from radar.store import Store

    url = ""
    for line in ENV.read_text(encoding="utf-8").splitlines():
        if line.startswith("DATABASE_URL="):
            url = line.split("=", 1)[1].strip()
    store = Store(url=url)
    copied = {}
    if SQLITE.is_file():
        copied = store.seed_from_sqlite(SQLITE)
    counts = store.counts()
    store.close()
    print({"db": "postgres", "host": "127.0.0.1", "port": 5433, "name": "radar", "copied": copied, "counts": counts})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
