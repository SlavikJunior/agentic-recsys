from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from experiment_auditor.contracts import Source, canonical
from experiment_auditor.tools import ToolGateway


class Memory:
    """Episodic outcomes and verified facts; short-term state lives in LangGraph."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS episodes(
              run_id TEXT PRIMARY KEY, task_hash TEXT NOT NULL, outcome TEXT NOT NULL,
              payload TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS facts(
              key TEXT PRIMARY KEY, source_path TEXT NOT NULL, source_sha TEXT NOT NULL,
              revision INTEGER NOT NULL, expires REAL NOT NULL, payload TEXT NOT NULL);
            CREATE VIRTUAL TABLE IF NOT EXISTS fact_search USING fts5(key UNINDEXED, payload);
        """)

    def close(self) -> None:
        self.db.close()

    def episode(self, run_id: str, task_hash: str, outcome: str, payload: object) -> None:
        existing = self.db.execute(
            "SELECT task_hash FROM episodes WHERE run_id=?", (run_id,)
        ).fetchone()
        if existing and existing[0] != task_hash:
            raise ValueError("Run ID already belongs to another task")
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO episodes VALUES(?,?,?,?,?)",
                (run_id, task_hash, outcome, canonical(payload), time.time()),
            )

    def recent(self, limit: int = 3) -> list[dict[str, Any]]:
        rows = self.db.execute(
            "SELECT run_id,outcome,payload FROM episodes ORDER BY created DESC LIMIT ?", (limit,)
        ).fetchall()
        return [{"run_id": r[0], "outcome": r[1], "payload": json.loads(r[2])} for r in rows]

    def verify_fact(
        self, key: str, source: Path, payload: object, *, expected_sha: str, ttl: float = 86400
    ) -> None:
        if ttl <= 0:
            raise ValueError("TTL must be positive")
        # Сохраняем SHA проверенного snapshot, а не привязываем старый payload к новым байтам.
        ToolGateway(source.parent).read(
            Source(id="fact", path=source.name, kind="text", sha256=expected_sha)
        )
        row = self.db.execute("SELECT revision FROM facts WHERE key=?", (key,)).fetchone()
        revision = row[0] + 1 if row else 1
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO facts VALUES(?,?,?,?,?,?)",
                (
                    key,
                    str(source.absolute()),
                    expected_sha,
                    revision,
                    time.time() + ttl,
                    canonical(payload),
                ),
            )
            self.db.execute("DELETE FROM fact_search WHERE key=?", (key,))
            self.db.execute("INSERT INTO fact_search VALUES(?,?)", (key, canonical(payload)))

    def get_fact(self, key: str) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT source_path,source_sha,revision,expires,payload FROM facts WHERE key=?", (key,)
        ).fetchone()
        if not row:
            return None
        source = Path(row[0])
        if row[3] <= time.time():
            return None
        try:
            ToolGateway(source.parent).read(
                Source(id="fact", path=source.name, kind="text", sha256=row[1])
            )
        except (OSError, ValueError):
            return None
        return {"key": key, "revision": row[2], "source_sha": row[1], "payload": json.loads(row[4])}

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        # Фразовый поиск не даёт недоверенному запросу внедрить синтаксис FTS.
        phrase = '"' + query.replace('"', '""') + '"'
        rows = self.db.execute(
            "SELECT key FROM fact_search WHERE fact_search MATCH ? LIMIT ?", (phrase, limit)
        ).fetchall()
        return [fact for row in rows if (fact := self.get_fact(row[0])) is not None]

    def reserve_call(self, run_id: str, task_hash: str, maximum: int) -> None:
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS budgets("
            "run_id TEXT PRIMARY KEY, task_hash TEXT NOT NULL, calls INTEGER NOT NULL)"
        )
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO budgets VALUES(?,?,0)", (run_id, task_hash))
            row = self.db.execute(
                "SELECT task_hash,calls FROM budgets WHERE run_id=?", (run_id,)
            ).fetchone()
            if row is None or row[0] != task_hash:
                raise ValueError("Budget task fingerprint mismatch")
            if row[1] >= maximum:
                raise ValueError("Model call budget exhausted")
            self.db.execute("UPDATE budgets SET calls=calls+1 WHERE run_id=?", (run_id,))
