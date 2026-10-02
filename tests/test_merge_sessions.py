#!/usr/bin/env python3
"""Per-project session merge: union by id by default, deletion only on request.

``scripts/lib/merge_sessions.py`` is the half of the migration payload that decides
what a restore does to this machine's session store. It lives outside the package
(restore-migration.ps1 calls it as a helper), so it is loaded by path here.

Two properties matter more than the mechanics, and both are asserted below:

* a union never duplicates. A restore that can be run twice is the difference
  between a rehearsable deploy and a one-shot gamble, and "insert the archive's
  rounds" is exactly the kind of code that duplicates on the second run.
* deletion never happens by accident. ``--prune`` refuses an empty archive, because
  "the source has nothing to send" and "the source has nothing at all" must not look
  the same when the action is deletion.
"""

from __future__ import annotations

import importlib.util
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HELPER = REPO_ROOT / "scripts" / "lib" / "merge_sessions.py"


def _load_helper():
    spec = importlib.util.spec_from_file_location("merge_sessions", HELPER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


merge_sessions = _load_helper()


@pytest.fixture
def store_factory(tmp_path):
    """Build project stores (db + sessions/*.md) the way the engine does."""
    from forge_council.store import DiscussionStore

    def _make(name: str, sessions: list):
        directory = tmp_path / name
        directory.mkdir(parents=True, exist_ok=True)
        store = DiscussionStore(db_path=directory / "forge_council.db")
        for session in sessions:
            store.save(session)
        return directory

    return _make


@pytest.fixture
def two_sessions():
    from forge_council.engine import CouncilEngine
    from forge_council.models import AgentRole, DiscussionRound

    engine = CouncilEngine()
    out = []
    for topic in ("Session A", "Session B"):
        session = engine.build_session(topic, [AgentRole.ARCHITECT])
        member_id = session.members[0].id
        session.rounds.append(DiscussionRound(round_number=1, responses={member_id: f"{topic} response"}))
        session.synthesis = f"{topic} synthesis"
        out.append(session)
    return out


def _ids(directory: Path) -> set[str]:
    conn = sqlite3.connect(f"file:{directory / 'forge_council.db'}?mode=ro", uri=True)
    try:
        return {row[0] for row in conn.execute("select id from discussions")}
    finally:
        conn.close()


def _round_count(directory: Path) -> int:
    conn = sqlite3.connect(f"file:{directory / 'forge_council.db'}?mode=ro", uri=True)
    try:
        return conn.execute("select count(*) from discussion_rounds").fetchone()[0]
    finally:
        conn.close()


class TestUnionMerge:
    def test_fresh_machine_gets_the_whole_store(self, store_factory, two_sessions, tmp_path):
        archive = store_factory("archive", two_sessions)
        live = tmp_path / "live"
        result = merge_sessions.merge(archive, live)

        assert result["created_store"] is True
        assert set(result["added"]) == {s.id for s in two_sessions}
        assert _ids(live) == {s.id for s in two_sessions}
        assert len(list((live / "sessions").glob("*.md"))) == 2
        assert result["markdown_placed"] == 2

    def test_union_adds_missing_and_keeps_local(self, store_factory, two_sessions, tmp_path):
        archive = store_factory("archive", two_sessions)
        a, b = two_sessions
        live = store_factory("live", [a])          # B is not here yet

        result = merge_sessions.merge(archive, live)

        assert result["added"] == [b.id]
        assert result["kept"] == 1
        assert _ids(live) == {a.id, b.id}
        assert (live / "sessions").glob(f"*_{b.id}.md")

    def test_union_is_idempotent(self, store_factory, two_sessions, tmp_path):
        archive = store_factory("archive", two_sessions)
        live = store_factory("live", [two_sessions[0]])

        merge_sessions.merge(archive, live)
        rounds_after_first = _round_count(live)
        second = merge_sessions.merge(archive, live)

        assert second["added"] == []
        assert _round_count(live) == rounds_after_first      # no duplicated rounds
        assert len(list((live / "sessions").glob("*.md"))) == 2

    def test_local_sessions_are_never_touched(self, store_factory, two_sessions, tmp_path):
        archive = store_factory("archive", [two_sessions[0]])
        live = store_factory("live", [two_sessions[1]])
        merge_sessions.merge(archive, live)
        assert _ids(live) == {two_sessions[0].id, two_sessions[1].id}

    def test_missing_transcript_is_repaired(self, store_factory, two_sessions, tmp_path):
        archive = store_factory("archive", two_sessions)
        live = store_factory("live", two_sessions)          # same sessions...
        for md in (live / "sessions").glob("*.md"):
            md.unlink()                                     # ...but the transcripts are gone
        result = merge_sessions.merge(archive, live)
        assert result["added"] == []
        assert len(list((live / "sessions").glob("*.md"))) == 2

    def test_local_project_marker_wins(self, store_factory, two_sessions, tmp_path):
        archive = store_factory("archive", two_sessions)
        (archive / ".project-marker").write_text("project=archive\n", encoding="utf-8")
        live = store_factory("live", [])
        (live / ".project-marker").write_text("project=local\n", encoding="utf-8")
        merge_sessions.merge(archive, live)
        assert (live / ".project-marker").read_text(encoding="utf-8") == "project=local\n"

    def test_dry_run_reports_the_plan_and_changes_nothing(self, store_factory, two_sessions, tmp_path):
        archive = store_factory("archive", two_sessions)
        live = tmp_path / "live"
        result = merge_sessions.merge(archive, live, dry_run=True)
        assert set(result["added"]) == {s.id for s in two_sessions}
        assert not (live / "forge_council.db").exists()


class TestPrune:
    def test_prune_deletes_what_the_archive_lacks(self, store_factory, two_sessions, tmp_path):
        a, b = two_sessions
        archive = store_factory("archive", [a])
        live = store_factory("live", [a, b])

        result = merge_sessions.merge(archive, live, prune=True)

        assert result["pruned"] == [b.id]
        assert _ids(live) == {a.id}
        assert not list((live / "sessions").glob(f"*_{b.id}.md"))

    def test_prune_takes_the_experiences_with_it(self, store_factory, two_sessions, tmp_path):
        """R5: a deleted session's experiences must go too, or they are orphans."""
        a, b = two_sessions
        archive = store_factory("archive", [a])
        live = store_factory("live", [a, b])

        growth = tmp_path / "experiences.db"
        conn = sqlite3.connect(growth)
        conn.execute("create table experiences (id text primary key, session_id text)")
        conn.execute("insert into experiences values ('e1', ?)", (a.id,))
        conn.execute("insert into experiences values ('e2', ?)", (b.id,))
        conn.commit()
        conn.close()

        result = merge_sessions.merge(archive, live, prune=True, growth_db=growth)

        assert result["pruned_experiences"] == 1
        conn = sqlite3.connect(f"file:{growth}?mode=ro", uri=True)
        remaining = [r[0] for r in conn.execute("select id from experiences")]
        conn.close()
        assert remaining == ["e1"]

    def test_prune_refuses_an_empty_archive(self, store_factory, two_sessions, tmp_path):
        archive = store_factory("archive", [])
        live = store_factory("live", two_sessions)
        with pytest.raises(RuntimeError, match="refusing to prune"):
            merge_sessions.merge(archive, live, prune=True)
        assert _ids(live) == {s.id for s in two_sessions}

    def test_prune_dry_run_reports_without_deleting(self, store_factory, two_sessions, tmp_path):
        a, b = two_sessions
        archive = store_factory("archive", [a])
        live = store_factory("live", [a, b])
        result = merge_sessions.merge(archive, live, prune=True, dry_run=True)
        assert result["pruned"] == [b.id]
        assert _ids(live) == {a.id, b.id}


class TestHelperCli:
    def test_missing_archive_is_reported_as_json(self, tmp_path):
        proc = subprocess.run(
            [sys.executable, str(HELPER), "--archive", str(tmp_path / "nope"),
             "--live", str(tmp_path / "live")],
            capture_output=True, text=True,
        )
        assert proc.returncode == 2
        assert "no forge_council.db" in json.loads(proc.stdout)["error"]

    def test_empty_archive_prune_exits_three(self, store_factory, two_sessions, tmp_path):
        archive = store_factory("archive", [])
        live = store_factory("live", two_sessions)
        proc = subprocess.run(
            [sys.executable, str(HELPER), "--archive", str(archive), "--live", str(live), "--prune"],
            capture_output=True, text=True,
        )
        assert proc.returncode == 3
        assert "refusing to prune" in json.loads(proc.stdout)["error"]

    def test_successful_merge_prints_json(self, store_factory, two_sessions, tmp_path):
        archive = store_factory("archive", two_sessions)
        live = tmp_path / "live"
        proc = subprocess.run(
            [sys.executable, str(HELPER), "--archive", str(archive), "--live", str(live)],
            capture_output=True, text=True,
        )
        assert proc.returncode == 0
        assert len(json.loads(proc.stdout)["added"]) == 2
