"""Tests for DiscussionStore."""

import pytest
from pathlib import Path

from forge_council.store import DiscussionStore


class TestDiscussionStore:
    def test_init_creates_db(self, tmp_path):
        """Store initialization creates the database file."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        assert store.db_path.exists()

    def test_save_and_list(self, tmp_path):
        """Save a session and verify it appears in the list."""
        store = DiscussionStore(db_path=tmp_path / "test.db")

        from forge_council.engine import CouncilEngine
        from forge_council.models import AgentRole

        engine = CouncilEngine()
        session = engine.build_session(
            "Test persistence",
            [AgentRole.ARCHITECT, AgentRole.DEVELOPER],
        )

        # Manually add a round (avoid API call)
        from forge_council.models import DiscussionRound
        session.rounds.append(
            DiscussionRound(round_number=1, responses={"mock": "test response"})
        )
        session.synthesis = "Test synthesis"

        md_path = store.save(session)
        assert Path(md_path).exists()

        recent = store.list_recent(limit=5)
        assert len(recent) >= 1
        assert recent[0]["topic"] == "Test persistence"

    def test_stats(self, tmp_path):
        """Stats returns correct counts."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        stats = store.stats()
        assert "total" in stats
        assert "by_mode" in stats
        assert "today" in stats

    def test_markdown_output(self, tmp_path):
        """Markdown output contains expected sections."""
        store = DiscussionStore(db_path=tmp_path / "test.db")

        from forge_council.engine import CouncilEngine
        from forge_council.models import AgentRole, DiscussionRound

        engine = CouncilEngine()
        session = engine.build_session(
            "Markdown test",
            [AgentRole.REVIEWER],
        )
        session.rounds.append(
            DiscussionRound(round_number=1, responses={"mock": "review content"})
        )
        session.synthesis = "Final verdict: approved"

        md_path = store.save(session)
        content = Path(md_path).read_text(encoding="utf-8")

        assert "# Markdown test" in content
        assert "## Round 1" in content
        assert "## Synthesis" in content
        assert "Final verdict: approved" in content
        assert "TheOpponent" in content
