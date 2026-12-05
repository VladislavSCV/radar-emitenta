"""Журнал сигналов, память событий и комментарии.

Прод: Postgres по DATABASE_URL. Тесты и запасной путь: файл SQLite.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .pipeline import ROOT

DB_PATH = ROOT / "data" / "radar.db"

_TABLES = ("seen", "runs", "checks", "signals", "comments")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def open_store() -> "Store":
    """Боевой путь сервера и агента: Postgres, если в .env есть DATABASE_URL."""
    from .corpus import load_env

    env = load_env(ROOT / ".env")
    url = (os.environ.get("DATABASE_URL") or env.get("DATABASE_URL") or "").strip()
    if url.startswith("postgres"):
        return Store(url=url)
    return Store()


class Store:
    def __init__(self, path: Path | None = None, url: str | None = None):
        self.url = (url or "").strip()
        if self.url.startswith("postgres"):
            self.kind = "postgres"
            self.path = None
            import psycopg
            from psycopg.rows import dict_row

            self.conn = psycopg.connect(self.url, row_factory=dict_row)
        else:
            self.kind = "sqlite"
            self.path = Path(path) if path else DB_PATH
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(self.path, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
        self._init()

    def close(self) -> None:
        self.conn.close()

    def _q(self, sql: str) -> str:
        if self.kind == "postgres":
            return sql.replace("?", "%s")
        return sql

    def _exec(self, sql: str, params: tuple = ()):
        return self.conn.execute(self._q(sql), params)

    def _init(self) -> None:
        if self.kind == "sqlite":
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS seen (
                  instrument_id TEXT PRIMARY KEY,
                  name TEXT,
                  fingerprint TEXT NOT NULL,
                  kind TEXT,
                  updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS runs (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  started_at TEXT NOT NULL,
                  finished_at TEXT,
                  outcome TEXT,
                  new_count INTEGER DEFAULT 0,
                  quiet_count INTEGER DEFAULT 0,
                  baseline_count INTEGER DEFAULT 0,
                  detail TEXT
                );
                CREATE TABLE IF NOT EXISTS checks (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  run_id INTEGER,
                  instrument_id TEXT,
                  name TEXT,
                  fingerprint TEXT,
                  outcome TEXT,
                  kind TEXT,
                  created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS signals (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  run_id INTEGER,
                  instrument_id TEXT,
                  name TEXT,
                  level TEXT,
                  event_type TEXT,
                  headline TEXT,
                  outcome TEXT,
                  fingerprint TEXT,
                  created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS comments (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  thread_key TEXT NOT NULL,
                  author TEXT NOT NULL,
                  body TEXT NOT NULL,
                  created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS notices (
                  fingerprint TEXT NOT NULL,
                  channel TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  PRIMARY KEY (fingerprint, channel)
                );
                """
            )
        else:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS seen (
                  instrument_id TEXT PRIMARY KEY,
                  name TEXT,
                  fingerprint TEXT NOT NULL,
                  kind TEXT,
                  updated_at TEXT NOT NULL
                )
                """
            )
            for table, extra in (
                ("runs", """
                  started_at TEXT NOT NULL,
                  finished_at TEXT,
                  outcome TEXT,
                  new_count INTEGER DEFAULT 0,
                  quiet_count INTEGER DEFAULT 0,
                  baseline_count INTEGER DEFAULT 0,
                  detail TEXT
                """),
                ("checks", """
                  run_id BIGINT,
                  instrument_id TEXT,
                  name TEXT,
                  fingerprint TEXT,
                  outcome TEXT,
                  kind TEXT,
                  created_at TEXT NOT NULL
                """),
                ("signals", """
                  run_id BIGINT,
                  instrument_id TEXT,
                  name TEXT,
                  level TEXT,
                  event_type TEXT,
                  headline TEXT,
                  outcome TEXT,
                  fingerprint TEXT,
                  created_at TEXT NOT NULL
                """),
                ("comments", """
                  thread_key TEXT NOT NULL,
                  author TEXT NOT NULL,
                  body TEXT NOT NULL,
                  created_at TEXT NOT NULL
                """),
            ):
                self.conn.execute(
                    f"""
                    CREATE TABLE IF NOT EXISTS {table} (
                      id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                      {extra}
                    )
                    """
                )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS notices (
                  fingerprint TEXT NOT NULL,
                  channel TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  PRIMARY KEY (fingerprint, channel)
                )
                """
            )
        self.conn.commit()

    def _row(self, row) -> dict[str, Any] | None:
        if row is None:
            return None
        return dict(row)

    def get_seen(self, instrument_id: str) -> dict[str, Any] | None:
        row = self._exec(
            "SELECT * FROM seen WHERE instrument_id = ?", (instrument_id,)
        ).fetchone()
        return self._row(row)

    def upsert_seen(self, instrument_id: str, name: str, fingerprint: str, kind: str) -> None:
        self._exec(
            """
            INSERT INTO seen (instrument_id, name, fingerprint, kind, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (instrument_id) DO UPDATE SET
              name=excluded.name,
              fingerprint=excluded.fingerprint,
              kind=excluded.kind,
              updated_at=excluded.updated_at
            """,
            (instrument_id, name, fingerprint, kind, utc_now()),
        )
        self.conn.commit()

    def start_run(self) -> int:
        row = self._exec(
            "INSERT INTO runs (started_at) VALUES (?) RETURNING id", (utc_now(),)
        ).fetchone()
        self.conn.commit()
        return int(self._row(row)["id"])

    def finish_run(self, run_id: int, outcome: str, new_count: int,
                   quiet_count: int, baseline_count: int, detail: str = "") -> None:
        self._exec(
            """
            UPDATE runs
            SET finished_at=?, outcome=?, new_count=?, quiet_count=?, baseline_count=?, detail=?
            WHERE id=?
            """,
            (utc_now(), outcome, new_count, quiet_count, baseline_count, detail, run_id),
        )
        self.conn.commit()

    def add_check(self, run_id: int, instrument_id: str, name: str, fingerprint: str,
                  outcome: str, kind: str) -> None:
        self._exec(
            """
            INSERT INTO checks (run_id, instrument_id, name, fingerprint, outcome, kind, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (run_id, instrument_id, name, fingerprint, outcome, kind, utc_now()),
        )
        self.conn.commit()

    def add_signal(self, run_id: int, instrument_id: str, name: str, level: str,
                   event_type: str, headline: str, outcome: str, fingerprint: str) -> None:
        self._exec(
            """
            INSERT INTO signals (
              run_id, instrument_id, name, level, event_type, headline, outcome, fingerprint, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (run_id, instrument_id, name, level, event_type, headline, outcome, fingerprint, utc_now()),
        )
        self.conn.commit()

    def add_comment(self, thread_key: str, author: str, body: str) -> dict[str, Any]:
        created = utc_now()
        row = self._exec(
            """
            INSERT INTO comments (thread_key, author, body, created_at)
            VALUES (?, ?, ?, ?) RETURNING id
            """,
            (thread_key, author, body, created),
        ).fetchone()
        self.conn.commit()
        return {
            "id": int(self._row(row)["id"]),
            "thread_key": thread_key,
            "author": author,
            "body": body,
            "created_at": created,
        }

    def comments(self, thread_key: str) -> list[dict[str, Any]]:
        rows = self._exec(
            """
            SELECT id, thread_key, author, body, created_at
            FROM comments WHERE thread_key = ? ORDER BY id
            """,
            (thread_key,),
        ).fetchall()
        return [dict(r) for r in rows]

    def last_run(self) -> dict[str, Any] | None:
        row = self._exec("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
        return self._row(row)

    def last_finished_run(self) -> dict[str, Any] | None:
        """Последний завершённый прогон (outcome и detail заполнены)."""
        row = self._exec(
            "SELECT * FROM runs WHERE outcome IS NOT NULL AND detail IS NOT NULL AND detail <> '' "
            "ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return self._row(row)

    def recent_signals(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self._exec(
            """
            SELECT id, name, level, event_type, headline, outcome, created_at
            FROM signals ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def notice_sent(self, fingerprint: str, channel: str) -> bool:
        row = self._exec(
            "SELECT 1 AS n FROM notices WHERE fingerprint = ? AND channel = ?",
            (fingerprint, channel),
        ).fetchone()
        return row is not None

    def mark_notice(self, fingerprint: str, channel: str) -> None:
        self._exec(
            """
            INSERT INTO notices (fingerprint, channel, created_at) VALUES (?, ?, ?)
            ON CONFLICT (fingerprint, channel) DO NOTHING
            """,
            (fingerprint, channel, utc_now()),
        )
        self.conn.commit()

    def counts(self) -> dict[str, int]:
        out = {}
        for table in ("runs", "checks", "signals", "comments", "notices"):
            row = self._exec(f"SELECT COUNT(*) AS n FROM {table}").fetchone()
            out[table] = int(self._row(row)["n"])
        return out

    def seed_from_sqlite(self, path: Path) -> dict[str, int]:
        """Один перенос уже накопленного журнала. Повторно не копирует, если в Postgres уже есть прогоны."""
        if self.kind != "postgres":
            return {"skipped": 1}
        if self.counts()["runs"]:
            return {"skipped": 1}
        src = sqlite3.connect(path)
        src.row_factory = sqlite3.Row
        copied = {}
        plan = {
            "seen": ("instrument_id", "name", "fingerprint", "kind", "updated_at"),
            "runs": ("id", "started_at", "finished_at", "outcome", "new_count", "quiet_count", "baseline_count", "detail"),
            "checks": ("id", "run_id", "instrument_id", "name", "fingerprint", "outcome", "kind", "created_at"),
            "signals": ("id", "run_id", "instrument_id", "name", "level", "event_type", "headline", "outcome", "fingerprint", "created_at"),
            "comments": ("id", "thread_key", "author", "body", "created_at"),
        }
        for table, cols in plan.items():
            rows = src.execute(f"SELECT {', '.join(cols)} FROM {table}").fetchall()
            if not rows:
                copied[table] = 0
                continue
            marks = ", ".join("?" for _ in cols)
            sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({marks})"
            for row in rows:
                self._exec(sql, tuple(row[c] for c in cols))
            copied[table] = len(rows)
        for table in ("runs", "checks", "signals", "comments"):
            self._exec(
                f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                f"COALESCE((SELECT MAX(id) FROM {table}), 1), "
                f"(SELECT COUNT(*) FROM {table}) > 0)"
            )
        self.conn.commit()
        src.close()
        copied["skipped"] = 0
        return copied
