"""SQLite record of every story the bot has tried to post.

Statuses:
  sending   - a send is in flight (left behind only if the process died mid-send)
  uncertain - the request may or may not have reached Telegram; retried once
  sent      - Telegram confirmed the message
  abandoned - the single retry also failed; never sent again, to avoid duplicates
"""

from __future__ import annotations

import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS deliveries (
    story_id   INTEGER PRIMARY KEY,
    title      TEXT    NOT NULL,
    score      INTEGER NOT NULL,
    status     TEXT    NOT NULL CHECK (status IN ('sending', 'uncertain', 'sent', 'abandoned')),
    attempts   INTEGER NOT NULL DEFAULT 0,
    message_id INTEGER,
    updated_at INTEGER NOT NULL
)
"""


class Store:
    def __init__(self, path: str) -> None:
        self._db = sqlite3.connect(path, isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute(SCHEMA)

    def close(self) -> None:
        self._db.close()

    def known_ids(self) -> set[int]:
        return {row[0] for row in self._db.execute("SELECT story_id FROM deliveries")}

    def status(self, story_id: int) -> str | None:
        row = self._db.execute("SELECT status FROM deliveries WHERE story_id = ?", (story_id,)).fetchone()
        return row[0] if row else None

    def attempts(self, story_id: int) -> int:
        row = self._db.execute("SELECT attempts FROM deliveries WHERE story_id = ?", (story_id,)).fetchone()
        return row[0] if row else 0

    def mark_sending(self, story_id: int, title: str, score: int) -> None:
        self._db.execute(
            """
            INSERT INTO deliveries (story_id, title, score, status, attempts, updated_at)
            VALUES (?, ?, ?, 'sending', 1, ?)
            ON CONFLICT (story_id) DO UPDATE SET
                status = 'sending', score = excluded.score,
                attempts = attempts + 1, updated_at = excluded.updated_at
            """,
            (story_id, title, score, int(time.time())),
        )

    def _set(self, story_id: int, status: str, message_id: int | None = None) -> None:
        self._db.execute(
            "UPDATE deliveries SET status = ?, message_id = COALESCE(?, message_id), updated_at = ? "
            "WHERE story_id = ?",
            (status, message_id, int(time.time()), story_id),
        )

    def mark_sent(self, story_id: int, message_id: int) -> None:
        self._set(story_id, "sent", message_id)

    def mark_uncertain(self, story_id: int) -> None:
        self._set(story_id, "uncertain")

    def mark_abandoned(self, story_id: int) -> None:
        self._set(story_id, "abandoned")

    def forget(self, story_id: int) -> None:
        """Telegram definitely did not post it: drop the row so a later run can pick it up again."""
        self._db.execute("DELETE FROM deliveries WHERE story_id = ?", (story_id,))

    def next_uncertain(self) -> int | None:
        row = self._db.execute(
            "SELECT story_id FROM deliveries WHERE status = 'uncertain' ORDER BY updated_at LIMIT 1"
        ).fetchone()
        return row[0] if row else None

    def recover_interrupted(self) -> int:
        """A row still 'sending' at startup means the process died mid-send."""
        return self._db.execute(
            "UPDATE deliveries SET status = 'uncertain' WHERE status = 'sending'"
        ).rowcount
