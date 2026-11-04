"""Role memory — cross-project per-role experience tracking for expert growth.

Role experiences are **role attributes, not project attributes**: a
SystemArchitect learns across every project it has evaluated in.  The
experiences database is therefore shared at ``~/.forge-council/growth/
experiences.db`` so that calibration (L2) and evolution (L3) can
aggregate data across all projects and reach their thresholds.

Each experience records the project it originated from (``project_name``)
so callers can still scope queries when needed, but aggregation is
cross-project by default.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from forge_council.data_dir import detect_project_name, resolve_db_path, resolve_growth_db_path
from forge_council.models import AgentRole, Experience

logger = logging.getLogger(__name__)

__all__ = ["RoleMemory"]


# ─── SQLite retry helper ───────────────────────────────────────────────────────

_MAX_RETRIES = 5
_RETRY_BASE_DELAY = 0.05  # seconds


def _with_retry(fn, max_retries: int = _MAX_RETRIES):
    """Execute a SQLite operation with automatic retry on database-locked errors.

    Uses ``time.sleep`` because these operations run on worker threads
    (via ``asyncio.to_thread`` from async callers).  When called directly
    from sync code the brief blocking is acceptable.
    """
    last_error: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            return fn()
        except sqlite3.OperationalError as e:
            if "database is locked" in str(e):
                last_error = e
                delay = _RETRY_BASE_DELAY * (2 ** (attempt - 1))
                logger.warning("SQLite locked, retry %d/%d after %.2fs", attempt, max_retries, delay)
                import time
                time.sleep(delay)
                continue
            raise
    raise last_error or RuntimeError("SQLite operation failed with no error recorded")


class RoleMemory:
    """Cross-project per-role experience store.

    Tracks each expert's evaluation history across ALL projects, enabling
    the engine to inject relevant past judgments into future discussions
    as context and enabling L2/L3 aggregation to reach calibration
    thresholds.
    """

    def __init__(self, db_path: str | Path | None = None):
        """Create a RoleMemory store.

        Args:
            db_path: Explicit database file path.  When ``None`` (default),
                the path is resolved via
                :func:`data_dir.resolve_growth_db_path`, which points to
                the shared cross-project growth database at
                ``~/.forge-council/growth/experiences.db``.
        """
        if db_path is None:
            self.db_path = resolve_growth_db_path()
        else:
            self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        def _create_tables():
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS schema_version (
                        version INTEGER PRIMARY KEY,
                        applied_at TEXT DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS experiences (
                        id TEXT PRIMARY KEY,
                        role TEXT NOT NULL,
                        topic TEXT NOT NULL,
                        topic_category TEXT DEFAULT '',
                        position TEXT NOT NULL,
                        reasoning_summary TEXT DEFAULT '',
                        outcome TEXT,
                        outcome_notes TEXT DEFAULT '',
                        session_id TEXT NOT NULL,
                        project_name TEXT DEFAULT '',
                        created_at TEXT NOT NULL,
                        calibrated_at TEXT
                    )
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_experiences_role
                    ON experiences(role)
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_experiences_outcome
                    ON experiences(outcome)
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_experiences_project
                    ON experiences(project_name)
                """)
                # v1: initial schema
                conn.execute(
                    "INSERT OR IGNORE INTO schema_version (version) VALUES (?)",
                    (1,),
                )
                # v2: add project_name column to track origin of each experience
                try:
                    conn.execute(
                        "ALTER TABLE experiences ADD COLUMN project_name TEXT DEFAULT ''"
                    )
                    conn.execute(
                        "INSERT OR IGNORE INTO schema_version (version) VALUES (?)",
                        (2,),
                    )
                    conn.execute("""
                        CREATE INDEX IF NOT EXISTS idx_experiences_project
                        ON experiences(project_name)
                    """)
                except sqlite3.OperationalError:
                    pass  # Column already exists
                conn.commit()

        _with_retry(_create_tables)

    def record(self, experience: Experience, project_name: str | None = None) -> str:
        """Store a new experience (uncallibrated). Returns the ID.

        Args:
            experience: The experience to record.
            project_name: Project this experience originated from. When
                ``None``, auto-detected from the environment.
        """
        if project_name is None:
            # Ambient fallback (env var / git origin of CWD).  This tag may
            # NOT match where the session was actually stored — e.g. a
            # workflow passing an explicit --data-dir while CWD sits in
            # another repo (hos-ralph 2026-09-08: session in hos-ralph,
            # experiences tagged 'documents', L2 could never find them).
            # The mismatch surfaces only weeks later at L2 time, so it must
            # be loud NOW, not silent.
            project_name = detect_project_name()
            logger.warning(
                "L1 experience tagged via CWD auto-detection as %r — pass "
                "project_name explicitly (engine project_name) so the tag "
                "matches the session's actual store",
                project_name,
            )

        def _do_insert():
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """INSERT INTO experiences
                       (id, role, topic, topic_category, position, reasoning_summary,
                        outcome, outcome_notes, session_id, project_name, created_at, calibrated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        experience.id,
                        experience.role.value,
                        experience.topic,
                        experience.topic_category,
                        experience.position,
                        experience.reasoning_summary,
                        experience.outcome,
                        experience.outcome_notes,
                        experience.session_id,
                        project_name,
                        experience.created_at.isoformat(),
                        experience.calibrated_at.isoformat() if experience.calibrated_at else None,
                    ),
                )
                conn.commit()
            return experience.id

        return _with_retry(_do_insert)

    def load_for_role(self, role: AgentRole, limit: int = 5) -> list[Experience]:
        """Load recent experiences for a specific role (cross-project by default).

        Loads all experiences regardless of calibration status, so that
        newly recorded experiences from L1 can be injected into future
        discussion prompts immediately (without waiting for L2 calibration).
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT * FROM experiences
                   WHERE role = ?
                   ORDER BY created_at DESC LIMIT ?""",
                (role.value, limit),
            ).fetchall()
            return [self._row_to_experience(r) for r in rows]

    def load_uncalibrated(self, limit: int = 20) -> list[Experience]:
        """Load experiences that haven't been calibrated yet (cross-project)."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT * FROM experiences
                   WHERE outcome IS NULL
                   ORDER BY created_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
            return [self._row_to_experience(r) for r in rows]

    def calibrate(self, experience_id: str, outcome: str, notes: str = "") -> bool:
        """Mark an experience as calibrated with its outcome."""
        def _do_update():
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    """UPDATE experiences
                       SET outcome = ?, outcome_notes = ?, calibrated_at = ?
                       WHERE id = ?""",
                    (outcome, notes, datetime.now().isoformat(), experience_id),
                )
                conn.commit()
                return cursor.rowcount > 0

        return _with_retry(_do_update)

    def update_text(self, experience_id: str, position: str, reasoning_summary: str) -> bool:
        """Rewrite an experience's position/reasoning (data-quality repair).

        Used by ``forge-council audit --repair`` for rows recorded before the
        thinking-block extraction fix, where ``position`` held the model's
        planning preamble instead of its stance.
        """
        def _do_update():
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    """UPDATE experiences
                       SET position = ?, reasoning_summary = ?
                       WHERE id = ?""",
                    (position, reasoning_summary, experience_id),
                )
                conn.commit()
                return cursor.rowcount > 0

        return _with_retry(_do_update)

    def delete(self, experience_id: str) -> bool:
        """Delete one experience row (data-quality cleanup).

        Used by ``forge-council audit --delete-unrepairable`` for rows whose
        position is a planning preamble and whose stored response has no
        recoverable stance.  Such a row cannot be calibrated honestly, so
        keeping it only feeds L3 noise.
        """
        def _do_delete():
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    "DELETE FROM experiences WHERE id = ?", (experience_id,)
                )
                conn.commit()
                return cursor.rowcount > 0

        return _with_retry(_do_delete)

    def reset_calibration(self, experience_id: str) -> bool:
        """Clear an outcome that was judged against corrupted position text.

        Repair without a reset would leave an outcome whose evidence (the old
        position) no longer exists, which is worse than uncalibrated: L3 would
        evolve from a verdict about text the store no longer contains.
        """
        def _do_update():
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    """UPDATE experiences
                       SET outcome = NULL, outcome_notes = '', calibrated_at = NULL
                       WHERE id = ?""",
                    (experience_id,),
                )
                conn.commit()
                return cursor.rowcount > 0

        return _with_retry(_do_update)

    def reset_session_calibration(self, session_id: str) -> int:
        """Clear L2 for every experience in a session.

        Called when a real-world outcome is recorded: an earlier calibration
        against the council's own synthesis must not survive, otherwise the
        weekly ``calibrate --all`` has already marked the row and the real
        ground truth is never read.  Returns the number of rows reset.
        """
        def _do_update():
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    """UPDATE experiences
                       SET outcome = NULL, outcome_notes = '', calibrated_at = NULL
                       WHERE session_id = ?""",
                    (session_id,),
                )
                conn.commit()
                return cursor.rowcount

        return _with_retry(_do_update)

    def delete_session(self, session_id: str) -> int:
        """Remove all experiences recorded for a session (orphan cleanup).

        Used when a discussion's L1 experiences were recorded inside the engine
        but the session never reached the store (e.g. the store save failed):
        the experiences could never be calibrated, yet they would inflate
        ``count_sessions`` / ``load_uncalibrated`` and poison the growth floor.
        """
        def _do_delete():
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    "DELETE FROM experiences WHERE session_id = ?", (session_id,)
                )
                conn.commit()
                return cursor.rowcount

        return _with_retry(_do_delete)

    def stats(self) -> dict[str, Any]:
        """Get memory statistics (cross-project)."""
        with sqlite3.connect(self.db_path) as conn:
            total = conn.execute("SELECT COUNT(*) FROM experiences").fetchone()[0]
            calibrated = conn.execute(
                "SELECT COUNT(*) FROM experiences WHERE outcome IS NOT NULL"
            ).fetchone()[0]
            by_role = conn.execute(
                "SELECT role, COUNT(*) FROM experiences GROUP BY role"
            ).fetchall()
            by_outcome = conn.execute(
                "SELECT outcome, COUNT(*) FROM experiences WHERE outcome IS NOT NULL GROUP BY outcome"
            ).fetchall()
            by_project = conn.execute(
                "SELECT project_name, COUNT(*) FROM experiences GROUP BY project_name"
            ).fetchall()
            return {
                "total": total,
                "calibrated": calibrated,
                "uncalibrated": total - calibrated,
                "by_role": dict(by_role),
                "by_outcome": dict(by_outcome),
                "by_project": dict(by_project),
            }

    def count_sessions(self, project_name: str | None = None) -> int:
        """Number of distinct discussions that produced experiences in the growth DB.

        This is the data gate for the L2/L3 growth loop: calibrating or evolving
        from a handful of sessions fits noise to noise. When ``project_name`` is
        given, only count sessions from that project; otherwise count across all
        projects (the growth system is shared).
        """
        with sqlite3.connect(self.db_path) as conn:
            if project_name:
                row = conn.execute(
                    """SELECT COUNT(DISTINCT session_id) FROM experiences
                       WHERE project_name = ?""",
                    (project_name,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT COUNT(DISTINCT session_id) FROM experiences"
                ).fetchone()
            return int(row[0])

    def all_records(self) -> list[dict[str, Any]]:
        """Every experience as a plain dict, ordered by id.

        Ordered by id rather than ``created_at`` because ids are stable and
        never reordered, which is what keeps the exported baseline's diff to
        the records that actually changed.
        """
        def _do_select():
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("SELECT * FROM experiences ORDER BY id").fetchall()
            return [dict(row) for row in rows]

        return _with_retry(_do_select)

    def import_records(self, records: Iterable[dict[str, Any]]) -> dict[str, int]:
        """Merge externally-sourced experience records into this store.

        Append-only by design: never deletes, and a local row is never
        overwritten except to receive calibration it lacks.  The baseline is a
        union of every machine's experience, so "the row already exists" is the
        normal case, not an error.

        Records with an unknown role are skipped rather than raising — a
        baseline may have been produced by a version that knew roles this one
        does not.
        """
        counts = {"inserted": 0, "updated": 0, "skipped": 0}

        def _do_merge():
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                for record in records:
                    rid = record.get("id")
                    role = record.get("role")
                    if not rid or not role:
                        counts["skipped"] += 1
                        continue
                    try:
                        AgentRole(role)
                    except ValueError:
                        counts["skipped"] += 1
                        continue

                    row = conn.execute(
                        "SELECT outcome, calibrated_at FROM experiences WHERE id = ?",
                        (rid,),
                    ).fetchone()

                    if row is None:
                        conn.execute(
                            """INSERT INTO experiences
                               (id, role, topic, topic_category, position, reasoning_summary,
                                outcome, outcome_notes, session_id, project_name, created_at, calibrated_at)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            (
                                rid,
                                role,
                                record.get("topic", ""),
                                record.get("topic_category", ""),
                                record.get("position", ""),
                                record.get("reasoning_summary", ""),
                                record.get("outcome"),
                                record.get("outcome_notes", ""),
                                record.get("session_id", ""),
                                record.get("project_name", ""),
                                record.get("created_at", ""),
                                record.get("calibrated_at"),
                            ),
                        )
                        counts["inserted"] += 1
                    elif not row["calibrated_at"] and record.get("calibrated_at"):
                        conn.execute(
                            """UPDATE experiences
                               SET outcome = ?, outcome_notes = ?, calibrated_at = ?
                               WHERE id = ?""",
                            (
                                record.get("outcome"),
                                record.get("outcome_notes", ""),
                                record["calibrated_at"],
                                rid,
                            ),
                        )
                        counts["updated"] += 1
                    else:
                        counts["skipped"] += 1
                conn.commit()

        _with_retry(_do_merge)
        return counts

    def _row_to_experience(self, row: sqlite3.Row) -> Experience:
        return Experience(
            id=row["id"],
            role=AgentRole(row["role"]),
            topic=row["topic"],
            topic_category=row["topic_category"],
            position=row["position"],
            reasoning_summary=row["reasoning_summary"],
            outcome=row["outcome"],
            outcome_notes=row["outcome_notes"] or "",
            session_id=row["session_id"],
            project_name=row["project_name"] if "project_name" in row.keys() else "",
            created_at=datetime.fromisoformat(row["created_at"]),
            calibrated_at=(
                datetime.fromisoformat(row["calibrated_at"])
                if row["calibrated_at"]
                else None
            ),
        )
