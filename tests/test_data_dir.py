"""Tests for centralized data directory resolution (data_dir.py)."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from forge_council.data_dir import (
    DEFAULT_DATA_ROOT,
    GROWTH_DATA_ROOT,
    _sanitize_name,
    detect_project_name,
    resolve_data_dir,
    resolve_db_path,
    resolve_growth_db_path,
)
from forge_council.memory import RoleMemory
from forge_council.models import DiscussionSession
from forge_council.store import DiscussionStore


class TestSanitizeName:
    def test_simple_name(self):
        assert _sanitize_name("MyProject") == "myproject"

    def test_special_chars(self):
        assert _sanitize_name("My Project (v2)") == "my-project-v2"

    def test_consecutive_hyphens(self):
        assert _sanitize_name("a---b") == "a-b"

    def test_leading_trailing_hyphens(self):
        assert _sanitize_name("-my-project-") == "my-project"

    def test_empty_string(self):
        assert _sanitize_name("") == "default"

    def test_only_special_chars(self):
        assert _sanitize_name("!@#$%") == "default"

    def test_dots_preserved(self):
        assert _sanitize_name("my.project") == "my.project"

    def test_underscores_preserved(self):
        assert _sanitize_name("my_project") == "my_project"


class TestDetectProjectName:
    def test_env_var_override(self):
        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": "custom-project"}):
            assert detect_project_name() == "custom-project"

    def test_git_remote_fallback(self, tmp_path):
        """When FORGE_COUNCIL_PROJECT is not set, try git remote."""
        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": ""}, clear=False):
            with patch("forge_council.data_dir.subprocess.run") as mock_run:
                from subprocess import CompletedProcess
                mock_run.return_value = CompletedProcess(
                    args=[], returncode=0,
                    stdout="https://github.com/user/my-repo.git\n",
                )
                assert detect_project_name() == "my-repo"

    def test_cwd_fallback(self, tmp_path):
        """When no env var and no git remote, use CWD basename."""
        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": ""}, clear=False):
            with patch("forge_council.data_dir.subprocess.run") as mock_run:
                from subprocess import CompletedProcess
                mock_run.return_value = CompletedProcess(
                    args=[], returncode=1, stdout=""
                )
                with patch("forge_council.data_dir.Path.cwd", return_value=Path("/home/user/MyCoolProject")):
                    assert detect_project_name() == "mycoolproject"

    def test_git_remote_ssh_format(self):
        """git@github.com:user/repo.git → repo"""
        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": ""}, clear=False):
            with patch("forge_council.data_dir.subprocess.run") as mock_run:
                from subprocess import CompletedProcess
                mock_run.return_value = CompletedProcess(
                    args=[], returncode=0,
                    stdout="git@github.com:user/quant-strategy.git\n",
                )
                assert detect_project_name() == "quant-strategy"


class TestResolveDataDir:
    def test_explicit_data_dir(self, tmp_path):
        """Explicit --data-dir takes absolute precedence."""
        custom = tmp_path / "my-data"
        result = resolve_data_dir(data_dir=str(custom))
        assert result == custom
        assert result.exists()

    def test_env_var_data_dir(self, tmp_path):
        """FORGE_COUNCIL_DATA_DIR env var is used when no explicit --data-dir."""
        custom = tmp_path / "env-data"
        with patch.dict(os.environ, {"FORGE_COUNCIL_DATA_DIR": str(custom)}):
            result = resolve_data_dir(data_dir=None)
            assert result == custom
            assert result.exists()

    def test_auto_detected_project(self):
        """When no explicit dir or env var, auto-detect from project name."""
        with patch.dict(os.environ, {"FORGE_COUNCIL_DATA_DIR": ""}, clear=False):
            with patch("forge_council.data_dir.detect_project_name", return_value="test-project"):
                result = resolve_data_dir(data_dir=None)
                assert result == DEFAULT_DATA_ROOT / "test-project"
                assert result.exists()

    def test_relative_data_dir_resolved_against_cwd(self, tmp_path):
        """Relative --data-dir is resolved against CWD."""
        with patch("forge_council.data_dir.Path.cwd", return_value=tmp_path):
            result = resolve_data_dir(data_dir="relative-dir")
            assert result == tmp_path / "relative-dir"
            assert result.exists()

    def test_explicit_project_name(self):
        """Explicit project_name parameter overrides auto-detection."""
        with patch.dict(os.environ, {"FORGE_COUNCIL_DATA_DIR": ""}, clear=False):
            result = resolve_data_dir(data_dir=None, project_name="explicit-name")
            assert result == DEFAULT_DATA_ROOT / "explicit-name"


class TestResolveDbPath:
    def test_default_db_path(self):
        """Default DB path is <data_dir>/forge_council.db."""
        with patch.dict(os.environ, {"FORGE_COUNCIL_DATA_DIR": ""}, clear=False):
            with patch("forge_council.data_dir.detect_project_name", return_value="test-proj"):
                db_path = resolve_db_path(data_dir=None)
                assert db_path.name == "forge_council.db"
                assert db_path.parent == DEFAULT_DATA_ROOT / "test-proj"

    def test_custom_db_filename(self, tmp_path):
        """Custom db_filename parameter."""
        custom = tmp_path / "my-data"
        db_path = resolve_db_path(data_dir=str(custom), db_filename="custom.db")
        assert db_path.name == "custom.db"
        assert db_path.parent == custom

    def test_explicit_data_dir(self, tmp_path):
        """Explicit data_dir produces correct db path."""
        custom = tmp_path / "explicit"
        db_path = resolve_db_path(data_dir=str(custom))
        assert db_path == custom / "forge_council.db"


class TestStoreDefaultPath:
    """Verify DiscussionStore and RoleMemory use centralized path by default."""

    def test_store_uses_resolve_db_path(self):
        """DiscussionStore() with no args uses resolve_db_path()."""
        with patch("forge_council.data_dir.detect_project_name", return_value="test-store"):
            store = DiscussionStore()
            assert "test-store" in str(store.db_path)
            assert store.db_path.name == "forge_council.db"

    def test_memory_uses_growth_db_path(self):
        """RoleMemory() with no args uses resolve_growth_db_path() (shared cross-project DB)."""
        memory = RoleMemory()
        assert memory.db_path == resolve_growth_db_path()
        assert "growth" in str(memory.db_path)
        assert memory.db_path.name == "experiences.db"

    def test_explicit_db_path_still_works(self, tmp_path):
        """Explicit db_path parameter is not affected by the refactor."""
        db = tmp_path / "custom.db"
        store = DiscussionStore(db_path=db)
        assert store.db_path == db

        memory = RoleMemory(db_path=tmp_path / "mem.db")
        assert memory.db_path == tmp_path / "mem.db"


class TestCrossProjectIsolation:
    """Verify different projects get separate databases."""

    def test_different_projects_separate_dbs(self, tmp_path):
        """Two project names produce two separate database files."""

        db_a = tmp_path / "project-a" / "forge_council.db"
        db_b = tmp_path / "project-b" / "forge_council.db"

        store_a = DiscussionStore(db_path=db_a)
        store_b = DiscussionStore(db_path=db_b)

        # Create sessions with distinct topics
        session_a = DiscussionSession(topic="Project A topic", members=[], mode="standard")
        session_b = DiscussionSession(topic="Project B topic", members=[], mode="standard")

        store_a.save(session_a)
        store_b.save(session_b)

        # Verify isolation
        recent_a = store_a.list_recent(limit=10)
        recent_b = store_b.list_recent(limit=10)
        assert len(recent_a) == 1
        assert len(recent_b) == 1
        assert recent_a[0]["topic"] == "Project A topic"
        assert recent_b[0]["topic"] == "Project B topic"
