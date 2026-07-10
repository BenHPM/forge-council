"""Persistence layer for ForgeCouncil — save/load discussion sessions."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from forge_council.models import CouncilMember, DiscussionRound, DiscussionSession

__all__ = ["DiscussionStore", "SessionStore"]


class DiscussionStore:
    """Store discussion sessions to SQLite + Markdown."""

    def __init__(self, db_path: str | Path = "output/discussions/forge_council.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Create tables if they don't exist."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS discussions (
                    id TEXT PRIMARY KEY,
                    topic TEXT NOT NULL,
                    mode TEXT DEFAULT 'standard',
                    members TEXT NOT NULL,
                    rounds_count INTEGER,
                    synthesis TEXT,
                    created_at TEXT,
                    saved_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS discussion_rounds (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    discussion_id TEXT NOT NULL,
                    round_number INTEGER NOT NULL,
                    member_responses TEXT NOT NULL,
                    member_errors TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (discussion_id) REFERENCES discussions(id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS schema_version (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute(
                "INSERT OR IGNORE INTO schema_version (version) VALUES (?)",
                (1,),
            )
            # Migration: add member_errors column to existing databases (v1 -> v2)
            try:
                conn.execute("ALTER TABLE discussion_rounds ADD COLUMN member_errors TEXT NOT NULL DEFAULT ''")
                conn.execute(
                    "INSERT OR IGNORE INTO schema_version (version) VALUES (?)",
                    (2,),
                )
            except sqlite3.OperationalError:
                pass  # Column already exists
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_discussions_created
                ON discussions(created_at)
            """)
            conn.commit()

    def save(self, session: DiscussionSession) -> str:
        """Save a discussion session. Returns the file path."""
        # Save to SQLite
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO discussions
                   (id, topic, mode, members, rounds_count, synthesis, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    session.id,
                    session.topic,
                    session.mode,
                    json.dumps([m.model_dump() for m in session.members]),
                    len(session.rounds),
                    session.synthesis,
                    session.created_at.isoformat(),
                ),
            )
            # Save rounds
            conn.execute("DELETE FROM discussion_rounds WHERE discussion_id = ?", (session.id,))
            for rnd in session.rounds:
                conn.execute(
                    "INSERT INTO discussion_rounds (discussion_id, round_number, member_responses, member_errors) VALUES (?, ?, ?, ?)",
                    (session.id, rnd.round_number, json.dumps(rnd.responses), json.dumps(rnd.errors)),
                )
            conn.commit()

        # Save to Markdown
        md_path = self._save_markdown(session)
        return str(md_path)

    def _save_markdown(self, session: DiscussionSession) -> Path:
        """Save discussion as a readable Markdown file."""
        output_dir = self.db_path.parent / "sessions"
        output_dir.mkdir(parents=True, exist_ok=True)

        date_str = session.created_at.strftime("%Y-%m-%d")
        safe_topic = "".join(c if c.isalnum() or c in " -_" else "" for c in session.topic)[:50]
        filename = f"{date_str}_{safe_topic}_{session.id}.md"

        lines = [
            f"# {session.topic}",
            "",
            f"- **ID:** {session.id}",
            f"- **Date:** {session.created_at.isoformat()}",
            f"- **Mode:** {session.mode}",
            f"- **Rounds:** {len(session.rounds)}",
            f"- **Members:** {', '.join(m.role.value for m in session.members)}",
            "",
            "---",
            "",
        ]

        for i, rnd in enumerate(session.rounds, 1):
            lines.append(f"## Round {i}")
            lines.append("")
            for member in session.members:
                response = rnd.responses.get(member.id, "")
                error = rnd.errors.get(member.id, "")
                if error:
                    lines.append(f"### [{member.role.value}] <span style='color:red'>失败</span>")
                    lines.append("")
                    lines.append(f"> {error}")
                    lines.append("")
                else:
                    lines.append(f"### [{member.role.value}]")
                    lines.append("")
                    lines.append(response)
                    lines.append("")

        lines.append("## Synthesis")
        lines.append("")
        lines.append(session.synthesis)
        lines.append("")

        path = output_dir / filename
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    def load(self, discussion_id: str) -> DiscussionSession | None:
        """Load a discussion by ID from SQLite + Markdown."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM discussions WHERE id = ?", (discussion_id,)
            ).fetchone()
            if not row:
                return None

            members_data = json.loads(row["members"])
            members = [
                CouncilMember(**m) for m in members_data
            ]

            # Load rounds
            round_rows = conn.execute(
                "SELECT round_number, member_responses, member_errors FROM discussion_rounds "
                "WHERE discussion_id = ? ORDER BY round_number",
                (discussion_id,),
            ).fetchall()

            rounds = [
                DiscussionRound(
                    round_number=r["round_number"],
                    responses=json.loads(r["member_responses"]),
                    errors=json.loads(r["member_errors"]),
                )
                for r in round_rows
            ]

            return DiscussionSession(
                id=row["id"],
                topic=row["topic"],
                mode=row["mode"],
                members=members,
                rounds=rounds,
                synthesis=row["synthesis"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )

    def list_recent(self, limit: int = 10) -> list[dict[str, Any]]:
        """List recent discussions."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, topic, mode, rounds_count, created_at FROM discussions ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def stats(self) -> dict[str, Any]:
        """Get discussion statistics."""
        with sqlite3.connect(self.db_path) as conn:
            total = conn.execute("SELECT COUNT(*) FROM discussions").fetchone()[0]
            by_mode = conn.execute(
                "SELECT mode, COUNT(*) FROM discussions GROUP BY mode"
            ).fetchall()
            recent = conn.execute(
                "SELECT COUNT(*) FROM discussions WHERE created_at > ?",
                (datetime.now().isoformat()[:10],),
            ).fetchone()[0]
            return {
                "total": total,
                "by_mode": dict(by_mode),
                "today": recent,
            }
