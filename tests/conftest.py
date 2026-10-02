"""Shared test fixtures for ForgeCouncil test suite."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from forge_council.engine import CouncilEngine, ModelTier
from forge_council.memory import RoleMemory
from forge_council.models import (
    AgentRole,
    CouncilMember,
    DiscussionRound,
    DiscussionSession,
    ModelConfig,
)
from forge_council.store import DiscussionStore


@pytest.fixture(autouse=True)
def _isolate_data_roots(tmp_path, monkeypatch):
    """No test may touch the real ``~/.forge-council`` tree.

    Tests that construct stores/engines without an explicit ``db_path``
    fall through to the default data root — by 2026-09-09 this had
    polluted forge-council's own production store with 374 'test'
    sessions.  Redirect both roots (projects + growth) for every test;
    all constants are referenced at call time, so patching the module
    attributes is sufficient.
    """
    from forge_council import data_dir

    monkeypatch.setattr(data_dir, "DEFAULT_DATA_ROOT", tmp_path / "projects")
    monkeypatch.setattr(data_dir, "GROWTH_DATA_ROOT", tmp_path / "growth")


@pytest.fixture(autouse=True)
def _isolate_local_config(tmp_path, monkeypatch):
    """No test may read the developer's own ``config.yaml``.

    That file is gitignored and machine-local (proxy URL, extra proxy headers,
    output ceilings), so leaving it visible makes the suite assert whatever this
    machine happens to be configured with — the ceilings test would pass here and
    fail on a box that raised them.  Point the loader at a path that does not
    exist, which is what "no local config" means.
    """
    import forge_council.config as config_module

    monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "absent-config.yaml")


@pytest.fixture
def tmp_db(tmp_path):
    """Provide a temporary SQLite database path."""
    return tmp_path / "test_forge_council.db"


@pytest.fixture
def store(tmp_db):
    """Provide a DiscussionStore with a temporary database."""
    return DiscussionStore(db_path=tmp_db)


@pytest.fixture
def memory(tmp_path):
    """Provide a RoleMemory with a temporary database."""
    return RoleMemory(db_path=tmp_path / "test_memory.db")


@pytest.fixture
def engine():
    """Provide a CouncilEngine with mocked API client (no real proxy calls)."""
    eng = CouncilEngine()
    # Replace the real Anthropic client with a mock to prevent real API calls
    eng.client = MagicMock()
    eng.client.messages = MagicMock()
    eng.client.messages.create = AsyncMock()
    return eng


@pytest.fixture
def mock_response():
    """Provide a factory for mock Anthropic API responses."""

    def _make(text: str = "Mock response from model."):
        block = MagicMock()
        block.text = text
        response = MagicMock()
        response.content = [block]
        return response

    return _make


@pytest.fixture
def sample_session():
    """Provide a sample DiscussionSession for testing."""
    engine = CouncilEngine()
    return engine.build_session(
        "Test topic for fixtures",
        [AgentRole.ARCHITECT, AgentRole.DEVELOPER],
    )


@pytest.fixture
def session_with_rounds():
    """Provide a DiscussionSession with 2 rounds of responses."""
    engine = CouncilEngine()
    session = engine.build_session(
        "Test with rounds",
        [AgentRole.ARCHITECT, AgentRole.DEVELOPER],
    )
    arch_id = session.members[0].id
    dev_id = session.members[1].id
    session.rounds.append(DiscussionRound(
        round_number=1,
        responses={arch_id: "Architect says build microservices", dev_id: "Developer says keep monolith"},
    ))
    session.rounds.append(DiscussionRound(
        round_number=2,
        responses={arch_id: "Architect concedes simplicity matters", dev_id: "Developer agrees to modular monolith"},
    ))
    session.synthesis = "Agreed on modular monolith approach"
    return session
