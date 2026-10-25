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

    def test_save_sweeps_stale_markdown_temp(self, tmp_path):
        """A *.md.tmp from a killed save is swept on the next save, a fresh one is not."""
        import os
        import time

        from forge_council.engine import CouncilEngine
        from forge_council.models import AgentRole, DiscussionRound

        store = DiscussionStore(db_path=tmp_path / "test.db")
        sessions = tmp_path / "sessions"
        sessions.mkdir(exist_ok=True)

        stale = sessions / "2026-01-01_old_abcdef123456.md.tmp"
        stale.write_text("")
        old = time.time() - 2 * 3600
        os.utime(stale, (old, old))
        fresh = sessions / "2026-01-01_new_abcdef123457.md.tmp"
        fresh.write_text("live")

        engine = CouncilEngine()
        session = engine.build_session("sweep", [AgentRole.ARCHITECT])
        session.rounds.append(DiscussionRound(round_number=1, responses={"m": "r"}))
        store.save(session)

        assert not stale.exists()
        assert fresh.exists()

    def test_save_cleans_temp_on_keyboard_interrupt(self, tmp_path, monkeypatch):
        """Ctrl+C during the commit must not leave the markdown temp behind."""
        from forge_council.engine import CouncilEngine
        from forge_council.models import AgentRole, DiscussionRound

        store = DiscussionStore(db_path=tmp_path / "test.db")
        engine = CouncilEngine()
        session = engine.build_session("interrupt", [AgentRole.ARCHITECT])
        session.rounds.append(DiscussionRound(round_number=1, responses={"m": "r"}))

        def interrupted(*args, **kwargs):
            raise KeyboardInterrupt

        monkeypatch.setattr("forge_council.store.sqlite3.connect", interrupted)
        with pytest.raises(KeyboardInterrupt):
            store.save(session)

        assert list((tmp_path / "sessions").glob("*.md.tmp")) == []


def test_list_degraded_reports_partial_and_failed_only(tmp_path):
    """The audit needs degradation reasons; list_recent carries neither."""
    from forge_council.engine import CouncilEngine
    from forge_council.models import AgentRole, DiscussionRound

    store = DiscussionStore(db_path=tmp_path / "test.db")
    engine = CouncilEngine()

    def _save(topic: str, completion: str, reasons: list[str]):
        session = engine.build_session(topic, [AgentRole.ARCHITECT])
        session.rounds.append(
            DiscussionRound(round_number=1, responses={"m": "r"})
        )
        session.synthesis = "s"
        session.completion = completion
        session.partial_reasons = reasons
        store.save(session)

    _save("clean", "complete", [])
    _save("degraded", "partial", ["one member hit the output ceiling"])
    _save("broken", "failed", ["all members failed"])

    rows = store.list_degraded()
    by_topic = {r["topic"]: r for r in rows}
    assert set(by_topic) == {"degraded", "broken"}
    assert "output ceiling" in by_topic["degraded"]["partial_reasons"]
    assert by_topic["broken"]["completion"] == "failed"
