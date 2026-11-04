"""Persistence layer for ForgeCouncil — save/load discussion sessions."""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from forge_council.data_dir import resolve_db_path
from forge_council.models import CouncilMember, DiscussionRound, DiscussionSession

logger = logging.getLogger(__name__)

# A *.md.tmp older than this belonged to a process killed before its own cleanup
# could run - a live temp exists for milliseconds.
_STALE_TMP_SECONDS = 3600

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
            # v3: meta_reviews table for meta-review self-check data
            conn.execute("""
                CREATE TABLE IF NOT EXISTS meta_reviews (
                    id TEXT PRIMARY KEY,
                    discussion_id TEXT NOT NULL,
                    covered_dimensions TEXT NOT NULL DEFAULT '[]',
                    skipped_dimensions TEXT NOT NULL DEFAULT '[]',
                    unintentional_gaps TEXT NOT NULL DEFAULT '[]',
                    blind_spot_signals TEXT NOT NULL DEFAULT '[]',
                    gut_feelings TEXT NOT NULL DEFAULT '[]',
                    next_suggestions TEXT NOT NULL DEFAULT '[]',
                    raw_response TEXT DEFAULT '',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (discussion_id) REFERENCES discussions(id)
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_meta_reviews_discussion
                ON meta_reviews(discussion_id)
            """)
            conn.execute(
                "INSERT OR IGNORE INTO schema_version (version) VALUES (?)",
                (3,),
            )
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_discussions_created
                ON discussions(created_at)
            """)
            # v4: boundedness — session completion status + per-round partial flag.
            # Old databases get the columns backfilled with their default values.
            for ddl in (
                "completion TEXT NOT NULL DEFAULT 'complete'",
                "partial_reasons TEXT NOT NULL DEFAULT ''",
            ):
                try:
                    conn.execute(f"ALTER TABLE discussions ADD COLUMN {ddl}")
                except sqlite3.OperationalError:
                    pass  # Column already exists
            try:
                conn.execute("ALTER TABLE discussion_rounds ADD COLUMN was_partial INTEGER NOT NULL DEFAULT 0")
            except sqlite3.OperationalError:
                pass  # Column already exists
            conn.execute(
                "INSERT OR IGNORE INTO schema_version (version) VALUES (?)",
                (4,),
            )
            # v5: caller-supplied real-world outcome.  Without it, L2 can only
            # judge an expert against the council's own synthesis — a
            # self-referential signal that produced 0 "rejected" verdicts in
            # 101 calibrations (2026-11-04 audit).
            try:
                conn.execute(
                    "ALTER TABLE discussions ADD COLUMN actual_outcome TEXT NOT NULL DEFAULT ''"
                )
            except sqlite3.OperationalError:
                pass  # Column already exists
            conn.execute(
                "INSERT OR IGNORE INTO schema_version (version) VALUES (?)",
                (5,),
            )
            conn.commit()

    def save(self, session: DiscussionSession) -> str:
        """Save a discussion session atomically to SQLite + Markdown.

        Writes Markdown to a temp file first, then commits SQLite, then
        atomically renames the temp file into place. If Markdown fails,
        SQLite is not committed — preventing dual-write inconsistency.
        """
        output_dir = self.db_path.parent / "sessions"
        output_dir.mkdir(parents=True, exist_ok=True)
        self._sweep_stale_tmp(output_dir)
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
                       (id, topic, mode, members, rounds_count, synthesis, created_at,
                        completion, partial_reasons, actual_outcome)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        session.id,
                        session.topic,
                        session.mode,
                        json.dumps([m.model_dump() for m in session.members]),
                        len(session.rounds),
                        session.synthesis,
                        session.created_at.isoformat(),
                        session.completion,
                        json.dumps(session.partial_reasons),
                        session.actual_outcome,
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
                           (discussion_id, round_number, member_responses, member_errors, was_partial)
                           VALUES (?, ?, ?, ?, ?)""",
                        (
                            session.id,
                            rnd.round_number,
                            json.dumps(rnd.responses),
                            json.dumps(rnd.errors),
                            1 if rnd.was_partial else 0,
                        ),
                    )
                conn.commit()

                # Save meta-review data if present
                if session.meta_review is not None:
                    mr = session.meta_review
                    # Delete existing meta-review first
                    conn.execute(
                        "DELETE FROM meta_reviews WHERE discussion_id = ?",
                        (session.id,),
                    )
                    conn.execute(
                        """INSERT INTO meta_reviews
                           (id, discussion_id, covered_dimensions, skipped_dimensions,
                            unintentional_gaps, blind_spot_signals, gut_feelings,
                            next_suggestions, raw_response, created_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            session.id,  # use session id as meta-review id for simplicity
                            session.id,
                            json.dumps([d.model_dump() for d in mr.covered_dimensions]),
                            json.dumps([d.model_dump() for d in mr.skipped_dimensions]),
                            json.dumps(mr.unintentional_gaps),
                            json.dumps([s.model_dump() for s in mr.blind_spot_signals]),
                            json.dumps(mr.gut_feelings),
                            json.dumps(mr.next_review_suggestions),
                            mr.raw_response,
                            session.created_at.isoformat(),
                        ),
                    )

            # ── Step 3: Atomically rename temp → final (handle overwrite on Windows) ─
            if final_path.exists():
                final_path.unlink()
            temp_path.rename(final_path)
            return str(final_path)

        except BaseException:
            # Clean up temp file on any failure — BaseException, not Exception:
            # a Ctrl+C raises KeyboardInterrupt, which the narrower clause let
            # through, leaving the temp behind.
            temp_path.unlink(missing_ok=True)
            raise

    def _sweep_stale_tmp(self, output_dir: Path) -> None:
        """Remove ``*.md.tmp`` left by a save that never reached its rename.

        ``save`` unlinks its own temp on failure, but a hard kill (timeout,
        TerminateProcess) runs no cleanup at all, and a crashed session id is
        never reused — so the file would sit in ``sessions/`` forever (found
        2026-10-04: a 0-byte ``.md.tmp`` in a live project).  An hour is far
        longer than a live temp lives, so a concurrent save is never swept.
        """
        cutoff = time.time() - _STALE_TMP_SECONDS
        for stale in output_dir.glob("*.md.tmp"):
            try:
                if stale.stat().st_mtime < cutoff:
                    stale.unlink()
                    logger.info("Removed stale markdown temp: %s", stale.name)
            except OSError:
                pass  # another process swept it first, or it is locked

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
        ]
        if session.completion != "complete":
            lines.append(f"- **Completion:** {session.completion}")
            for reason in session.partial_reasons:
                lines.append(f"  - {reason}")
            lines.append("")

        lines += [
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
        # A failed session (all members errored) has no synthesis — persist the
        # session honestly (history shows the attempt) instead of crashing on None.
        lines.append(session.synthesis or "")
        lines.append("")

        # Meta-review section
        if session.meta_review is not None:
            mr = session.meta_review
            lines.append("## Meta-Review")
            lines.append("")
            if mr.covered_dimensions:
                lines.append("### Covered Dimensions")
                for d in mr.covered_dimensions:
                    role_str = f" (by {', '.join(d.covered_by)})" if d.covered_by else ""
                    display = d.display_name or d.name
                    lines.append(f"- ✅ {display}{role_str}")
                lines.append("")
            if mr.skipped_dimensions:
                lines.append("### Skipped / Omitted Dimensions")
                for d in mr.skipped_dimensions:
                    display = d.display_name or d.name
                    if d.status == "skipped":
                        reason = f" — {d.skip_reason}" if d.skip_reason else ""
                        lines.append(f"- ⏭️ {display} (skipped{reason})")
                    else:
                        lines.append(f"- ❓ {display} (possibly omitted)")
                lines.append("")
            if mr.unintentional_gaps:
                lines.append("### Unintentional Gaps")
                for gap in mr.unintentional_gaps:
                    lines.append(f"- {gap}")
                lines.append("")
            if mr.blind_spot_signals:
                lines.append("### Blind-Spot Signals")
                for s in mr.blind_spot_signals:
                    severity_icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(s.severity, "⚪")
                    lines.append(f"- {severity_icon} **{s.signal_type}**: {s.description}")
                lines.append("")
            if mr.gut_feelings:
                lines.append("### Gut Feelings")
                for gf in mr.gut_feelings:
                    lines.append(f"- 🤔 {gf}")
                lines.append("")
            if mr.next_review_suggestions:
                lines.append("### Next Review Suggestions")
                for s in mr.next_review_suggestions:
                    lines.append(f"- → {s}")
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
                "SELECT round_number, member_responses, member_errors, was_partial "
                "FROM discussion_rounds "
                "WHERE discussion_id = ? ORDER BY round_number",
                (discussion_id,),
            ).fetchall()

            rounds = [
                DiscussionRound(
                    round_number=r["round_number"],
                    responses=json.loads(r["member_responses"]),
                    errors=json.loads(r["member_errors"]),
                    was_partial=bool(r["was_partial"]),
                )
                for r in round_rows
            ]

            # Load meta-review if present
            mr_row = conn.execute(
                "SELECT * FROM meta_reviews WHERE discussion_id = ?",
                (discussion_id,),
            ).fetchone()

            meta_review = None
            if mr_row:
                from forge_council.models import MetaReview, DimensionCoverage, BlindSpotSignal
                covered = [DimensionCoverage(**d) for d in json.loads(mr_row["covered_dimensions"])]
                skipped = [DimensionCoverage(**d) for d in json.loads(mr_row["skipped_dimensions"])]
                signals = [BlindSpotSignal(**s) for s in json.loads(mr_row["blind_spot_signals"])]
                meta_review = MetaReview(
                    covered_dimensions=covered,
                    skipped_dimensions=skipped,
                    unintentional_gaps=json.loads(mr_row["unintentional_gaps"]),
                    blind_spot_signals=signals,
                    gut_feelings=json.loads(mr_row["gut_feelings"]),
                    next_review_suggestions=json.loads(mr_row["next_suggestions"]),
                    raw_response=mr_row["raw_response"] or "",
                )

            # Boundedness state — backfill defaults for pre-v4 databases where
            # the columns don't exist yet.
            completion = (
                row["completion"] if "completion" in row.keys() else "complete"
            )
            partial_reasons = (
                json.loads(row["partial_reasons"]) if row["partial_reasons"] else []
            )
            actual_outcome = (
                row["actual_outcome"] if "actual_outcome" in row.keys() else ""
            )

            return DiscussionSession(
                id=row["id"],
                topic=row["topic"],
                mode=row["mode"],
                members=members,
                rounds=rounds,
                synthesis=row["synthesis"],
                actual_outcome=actual_outcome or "",
                created_at=datetime.fromisoformat(row["created_at"]),
                meta_review=meta_review,
                completion=completion,
                partial_reasons=partial_reasons,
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

    def list_degraded(self, limit: int = 50) -> list[dict[str, Any]]:
        """List discussions that are partial or failed, newest first.

        ``list_recent`` deliberately carries only summary columns; the data
        audit needs the degradation state and the exact reasons.
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT id, topic, completion, partial_reasons, created_at
                   FROM discussions
                   WHERE completion != 'complete'
                   ORDER BY created_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def set_actual_outcome(self, discussion_id: str, outcome: str) -> bool:
        """Attach the caller-supplied real-world outcome to a discussion.

        This is the only non-Council ground truth L2 can calibrate against.
        Returns ``False`` when the session does not exist in this store, so the
        CLI can report a wrong project/data-dir instead of silently doing nothing.
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "UPDATE discussions SET actual_outcome = ? WHERE id = ?",
                (outcome, discussion_id),
            )
            conn.commit()
            return cursor.rowcount > 0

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

    def load_meta_reviews(self, limit: int = 20) -> list[dict[str, Any]]:
        """Load recent meta-reviews for blind-spot signal detection."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM meta_reviews ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]
