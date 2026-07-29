"""Persistence layer for ForgeCouncil — save/load discussion sessions."""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from forge_council.data_dir import resolve_db_path
from forge_council.models import CouncilMember, DiscussionRound, DiscussionSession

logger = logging.getLogger(__name__)

__all__ = ["DiscussionStore"]


class DiscussionStore:
    """Store discussion sessions to SQLite + Markdown."""

    def __init__(self, db_path: str | Path | None = None):
        """Create a DiscussionStore.

        Args:
            db_path: Explicit database file path.  When ``None`` (default),
                the path is resolved via :func:`data_dir.resolve_db_path`,
                which uses the centralized ``~/.forge-council/projects/``
                layout with auto-detected project name.
        """
        if db_path is None:
            self.db_path = resolve_db_path()
        else:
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
        """Save a discussion session atomically to SQLite + Markdown.

        Writes Markdown to a temp file first, then commits SQLite, then
        atomically renames the temp file into place. If Markdown fails,
        SQLite is not committed — preventing dual-write inconsistency.
        """
        output_dir = self.db_path.parent / "sessions"
        output_dir.mkdir(parents=True, exist_ok=True)
        date_str = session.created_at.strftime("%Y-%m-%d")
        safe_topic = self._safe_topic(session.topic)
        filename = f"{date_str}_{safe_topic}_{session.id}.md"
        final_path = output_dir / filename
        temp_path = output_dir / f"{filename}.tmp"

        # ── Step 1: Write Markdown content to a temp file ──────────────────────
        lines = self._build_markdown_lines(session)
        try:
            temp_path.write_text("\n".join(lines), encoding="utf-8")
        except OSError as e:
            logger.error("Failed to write markdown report to temp file: %s", e)
            raise

        # ── Step 2: Commit to SQLite ──────────────────────────────────────────
        try:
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
                # Delete existing rounds first to prevent accumulation on re-save
                conn.execute(
                    "DELETE FROM discussion_rounds WHERE discussion_id = ?",
                    (session.id,),
                )
                # Insert fresh round data
                for rnd in session.rounds:
                    conn.execute(
                        """INSERT OR REPLACE INTO discussion_rounds
                           (discussion_id, round_number, member_responses, member_errors)
                           VALUES (?, ?, ?, ?)""",
                        (
                            session.id,
                            rnd.round_number,
                            json.dumps(rnd.responses),
                            json.dumps(rnd.errors),
                        ),
                    )
                conn.commit()

            # ── Step 3: Atomically rename temp → final (handle overwrite on Windows) ─
            if final_path.exists():
                final_path.unlink()
            temp_path.rename(final_path)
            return str(final_path)

        except Exception:
            # Clean up temp file on any failure
            temp_path.unlink(missing_ok=True)
            raise

    def _build_markdown_lines(self, session: DiscussionSession) -> list[str]:
        """Build markdown content lines for a discussion session."""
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
                    lines.append(f"### [{member.role.value}] *(failed)*")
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
        return lines

    @staticmethod
    def _safe_topic(topic: str) -> str:
        """Sanitize topic string for use in filenames."""
        return "".join(c if c.isalnum() or c in " -_" else "" for c in topic)[:50]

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
