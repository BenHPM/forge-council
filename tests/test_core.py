"""Tests for ForgeCouncil core modules."""

import pytest
from unittest.mock import patch

from forge_council.config import DEFAULT_TIER_MODELS, DEFAULT_PROXY_URL, get_model, get_proxy_url
from forge_council.engine import CouncilEngine, ModelTier
from forge_council.models import (
    AgentRole,
    CouncilMember,
    DiscussionRound,
    DiscussionSession,
    ModelConfig,
    Provider,
)


class TestModels:
    def test_model_config_defaults(self):
        config = ModelConfig(model_id="claude-sonnet-4-6")
        assert config.model_id == "claude-sonnet-4-6"
        assert config.provider == Provider.ANTHROPIC
        assert config.base_url == "http://127.0.0.1:15721"

    def test_council_member_creation(self):
        with patch("forge_council.config.use_tier_aliases", return_value=False):
            engine = CouncilEngine()
            member = engine.create_member(AgentRole.ARCHITECT, ModelTier.FAST)
            assert member.role == AgentRole.ARCHITECT
            assert member.model.model_id == "claude-sonnet-4-6"
            assert len(member.system_prompt) > 0

    def test_discussion_session_defaults(self):
        engine = CouncilEngine()
        session = engine.build_session(
            "Test topic",
            [AgentRole.ARCHITECT, AgentRole.DEVELOPER],
        )
        assert session.topic == "Test topic"
        assert len(session.members) == 2
        assert len(session.rounds) == 0
        assert session.mode == "standard"


class TestEngine:
    def test_role_perspectives_exist(self):
        """Every role should have a perspective description."""
        for role in AgentRole:
            assert role in CouncilEngine.ROLE_PERSPECTIVES
            assert len(CouncilEngine.ROLE_PERSPECTIVES[role]) > 10

    def test_role_prompts_exist(self):
        """Every role should have a system prompt template."""
        for role in AgentRole:
            assert role in CouncilEngine.ROLE_PROMPTS
            assert "{perspective}" in CouncilEngine.ROLE_PROMPTS[role]

    def test_create_member_different_tiers(self):
        """Fast and strong tiers should map to different models."""
        with patch("forge_council.config.use_tier_aliases", return_value=False):
            engine = CouncilEngine()
            fast = engine.create_member(AgentRole.DEVELOPER, ModelTier.FAST)
            strong = engine.create_member(AgentRole.DEVELOPER, ModelTier.STRONG)
            assert fast.model.model_id != strong.model.model_id
            assert fast.model.model_id == "claude-sonnet-4-6"
            assert strong.model.model_id == "claude-opus-4-8"


class TestConfig:
    def test_default_models(self):
        assert "haiku" in DEFAULT_TIER_MODELS
        assert "fable" in DEFAULT_TIER_MODELS
        assert "sonnet" in DEFAULT_TIER_MODELS
        assert "opus" in DEFAULT_TIER_MODELS

    def test_default_proxy_url(self):
        assert DEFAULT_PROXY_URL == "http://127.0.0.1:15721"

    def test_get_model_fast(self):
        model = get_model("fast")
        assert model == "claude-sonnet-4-6"

    def test_get_model_strong(self):
        model = get_model("strong")
        assert model == "claude-opus-4-8"

    def test_get_proxy_url(self):
        url = get_proxy_url()
        assert url == "http://127.0.0.1:15721"
