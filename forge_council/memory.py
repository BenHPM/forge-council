"""Role memory — per-role experience tracking for expert growth."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import sqlite3

from forge_council.models import AgentRole, Experience

__all__ = ["RoleMemory"]


class RoleMemory:
    """Per-role experience store.

    Tracks each expert's evaluation history, enabling the engine to inject
    relevant past judgments into future discussions as context.
    """

    def __init__(self, db_path: str | Path = "output/discussions/forge_council.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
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
            conn.commit()

    def record(self, experience: Experience) -> str:
        """Store a new experience (uncallibrated). Returns the ID."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO experiences
                   (id, role, topic, topic_category, position, reasoning_summary,
                    outcome, outcome_notes, session_id, created_at, calibrated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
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
                    experience.created_at.isoformat(),
                    experience.calibrated_at.isoformat() if experience.calibrated_at else None,
                ),
            )
            conn.commit()
        return experience.id

    def load_for_role(self, role: AgentRole, limit: int = 5) -> list[Experience]:
        """Load recent experiences for a specific role.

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
        """Load experiences that haven't been calibrated yet."""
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
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """UPDATE experiences
                   SET outcome = ?, outcome_notes = ?, calibrated_at = ?
                   WHERE id = ?""",
                (outcome, notes, datetime.now().isoformat(), experience_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def stats(self) -> dict[str, Any]:
        """Get memory statistics."""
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
            return {
                "total": total,
                "calibrated": calibrated,
                "uncalibrated": total - calibrated,
                "by_role": dict(by_role),
                "by_outcome": dict(by_outcome),
            }

    def _row_to_experience(self, row: sqlite3.Row) -> Experience:
        return Experience(
            id=row["id"],
            role=AgentRole(row["role"]),
            topic=row["topic"],
            topic_category=row["topic_category"],
            position=row["position"],
            reasoning_summary=row["reasoning_summary"],
            outcome=row["outcome"],
            outcome_notes=row["outcome_notes"],
            session_id=row["session_id"],
            created_at=datetime.fromisoformat(row["created_at"]),
            calibrated_at=(
                datetime.fromisoformat(row["calibrated_at"])
                if row["calibrated_at"]
                else None
            ),
        )
