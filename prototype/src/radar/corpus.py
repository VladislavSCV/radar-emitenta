"""Разбор файла сообщений эмитентов (ручная выгрузка, не парсинг сайта)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

_SEP = re.compile(r"\n={3,}\s*\n")
_DATE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")


@dataclass(frozen=True)
class Message:
    issuer: str
    published_at: str  # ISO date or raw
    source_url: str
    text: str
    index: int
    instrument: str = ""   # выпуск/бумага, если указан явно
    source_kind: str = ""  # media | disclosure | api | "" (не задан)


def _iso_date(raw: str) -> str:
    m = _DATE.search(raw or "")
    if not m:
        return ""
    try:
        return date(int(m[3]), int(m[2]), int(m[1])).isoformat()
    except ValueError:
        return ""


def _field(block: str, name: str) -> str:
    m = re.search(rf"^{re.escape(name)}:\s*(.*)$", block, re.M)
    return m.group(1).strip() if m else ""


def parse_corpus(raw: str) -> list[Message]:
    """Читает формат из data/e_disclosure_texts.txt. Инструкцию пропускает."""
    if not raw or not raw.strip():
        return []
    chunks = _SEP.split("\n" + raw.strip() + "\n")
    out: list[Message] = []
    for chunk in chunks:
        chunk = chunk.strip()
        if "ЭМИТЕНТ:" not in chunk:
            continue
        text_m = re.search(r"^ТЕКСТ:\s*\n?(.*)$", chunk, re.M | re.S)
        text = (text_m.group(1).strip() if text_m else "")
        if not text:
            continue
        issuer = _field(chunk, "ЭМИТЕНТ")
        if "<" in issuer or "вставьте" in text.lower() or text.startswith("<"):
            continue
        out.append(
            Message(
                issuer=issuer,
                published_at=_iso_date(_field(chunk, "ДАТА ПУБЛИКАЦИИ")),
                source_url=_field(chunk, "ССЫЛКА"),
                text=text,
                index=len(out),
                instrument=_field(chunk, "ВЫПУСК"),
                source_kind=_field(chunk, "ТИП ИСТОЧНИКА").lower(),
            )
        )
    return out


def load_corpus(path: Path) -> list[Message]:
    return parse_corpus(path.read_text(encoding="utf-8"))


def load_env(path: Path) -> dict[str, str]:
    """Читает .env; значения никуда не печатает."""
    env: dict[str, str] = {}
    if not path.is_file():
        return env
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        # не затираем уже заданное значение пустой строкой (дубли в .env)
        if key in env and env[key] and not val:
            continue
        env[key] = val
    return env
