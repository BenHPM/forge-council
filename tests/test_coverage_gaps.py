"""Tests for previously untested modules: members, json_utils, config, engine."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from forge_council.config import (
    DEFAULT_TIER_MODELS,
    _normalize_api_key,
    get_tier_models,
    use_tier_aliases,
)
from forge_council.engine import CouncilEngine, ModelTier
from forge_council.json_utils import _extract_balanced_object, extract_json
from forge_council.members import auto_select_roster, categorize_topic
from forge_council.models import AgentRole, DiscussionRound, Experience


# ─── auto_select_roster ──────────────────────────────────────────────────────

class TestAutoSelectRoster:
    def test_security_keyword(self):
        roles, rounds, reason = auto_select_roster("security vulnerability in auth")
        assert AgentRole.SECURITY in roles
        assert rounds == 3

    def test_auth_keyword(self):
        roles, rounds, reason = auto_select_roster("auth token validation")
        assert AgentRole.SECURITY in roles
        assert AgentRole.QA in roles
        assert rounds == 3

    def test_deploy_keyword(self):
        roles, rounds, reason = auto_select_roster("deploy to production")
        assert AgentRole.DEVOPS in roles
        assert rounds == 2

    def test_performance_keyword(self):
        roles, rounds, reason = auto_select_roster("performance optimization")
        assert AgentRole.DEVOPS in roles
        assert AgentRole.ARCHITECT in roles

    def test_database_keyword(self):
        roles, rounds, reason = auto_select_roster("database schema migration")
        assert AgentRole.DEVELOPER in roles
        assert AgentRole.ARCHITECT in roles

    def test_product_keyword(self):
        roles, rounds, reason = auto_select_roster("product feature prioritization")
        assert AgentRole.PRODUCT in roles

    def test_test_keyword(self):
        roles, rounds, reason = auto_select_roster("test coverage improvement")
        assert AgentRole.QA in roles

    def test_hiring_keyword(self):
        roles, rounds, reason = auto_select_roster("hiring a senior developer")
        assert AgentRole.TALENT in roles
        assert AgentRole.HIRING_MGR in roles

    def test_recruit_keyword(self):
        roles, rounds, reason = auto_select_roster("recruitment strategy")
        assert AgentRole.TALENT in roles

    def test_jd_keyword(self):
        roles, rounds, reason = auto_select_roster("JD review for CFO position")
        assert AgentRole.CZECH_LAW in roles

    def test_knowledge_keyword(self):
        roles, rounds, reason = auto_select_roster("knowledge management vault organization")
        assert AgentRole.DOCUMENTER in roles

    def test_research_keyword(self):
        roles, rounds, reason = auto_select_roster("deep research on market trends")
        assert AgentRole.RESEARCHER in roles

    def test_generic_fallback(self):
        roles, rounds, reason = auto_select_roster("random unrelated topic")
        assert AgentRole.ARCHITECT in roles
        assert AgentRole.DEVELOPER in roles
        assert AgentRole.REVIEWER in roles
        assert rounds == 3

    def test_max_members_truncation(self):
        roles, _, _ = auto_select_roster("hiring", max_members=2)
        assert len(roles) <= 2


# ─── categorize_topic ───────────────────────────────────────────────────────

class TestCategorizeTopic:
    def test_security_category(self):
        assert categorize_topic("security vulnerability scan") == "security"

    def test_performance_category(self):
        assert categorize_topic("latency optimization") == "performance"

    def test_architecture_category(self):
        assert categorize_topic("refactor monolith to microservices") == "architecture"

    def test_devops_category(self):
        assert categorize_topic("CI/CD pipeline setup") == "devops"

    def test_product_category(self):
        assert categorize_topic("feature roadmap planning") == "product"

    def test_testing_category(self):
        assert categorize_topic("test coverage analysis") == "testing"

    def test_data_category(self):
        assert categorize_topic("database migration strategy") == "data"

    def test_hiring_category(self):
        assert categorize_topic("hiring process review") == "hiring"

    def test_research_category(self):
        assert categorize_topic("research evidence quality") == "research"

    def test_knowledge_category(self):
        assert categorize_topic("knowledge vault organization") == "knowledge"

    def test_chinese_keywords(self):
        assert categorize_topic("招聘评审") == "hiring"
        assert categorize_topic("调研验证") == "research"
        assert categorize_topic("知识笔记整理") == "knowledge"

    def test_general_fallback(self):
        assert categorize_topic("something completely random") == "general"


# ─── extract_json ────────────────────────────────────────────────────────────

class TestExtractJson:
    def test_plain_json(self):
        result = extract_json('{"key": "value"}')
        assert result == {"key": "value"}

    def test_nested_json(self):
        result = extract_json('{"a": {"b": 1}}')
        assert result == {"a": {"b": 1}}

    def test_deeply_nested_json(self):
        result = extract_json('{"a": {"b": {"c": 3}}}')
        assert result == {"a": {"b": {"c": 3}}}

    def test_json_in_prose(self):
        result = extract_json('Here is the result: {"outcome": "confirmed", "data": {"x": 1}} end')
        assert result == {"outcome": "confirmed", "data": {"x": 1}}

    def test_markdown_fenced_json(self):
        result = extract_json('```json\n{"outcome": "rejected"}\n```')
        assert result == {"outcome": "rejected"}

    def test_markdown_fenced_no_lang(self):
        result = extract_json('```\n{"outcome": "partial"}\n```')
        assert result == {"outcome": "partial"}

    def test_brace_inside_string(self):
        result = extract_json('{"a": "}"}')
        assert result == {"a": "}"}

    def test_escaped_quote_in_string(self):
        result = extract_json('{"a": "he said \\"hello\\""}')
        assert result == {"a": 'he said "hello"'}

    def test_array_value(self):
        result = extract_json('{"items": [1, 2, 3]}')
        assert result == {"items": [1, 2, 3]}

    def test_multiple_nested_objects(self):
        result = extract_json('{"a": {"b": 1}, "c": {"d": 2}}')
        assert result == {"a": {"b": 1}, "c": {"d": 2}}

    def test_empty_object(self):
        result = extract_json('{}')
        assert result == {}

    def test_invalid_json_raises(self):
        with pytest.raises(json.JSONDecodeError):
            extract_json("not json at all")


class TestExtractBalancedObject:
    def test_simple_object(self):
        assert _extract_balanced_object('{"a": 1}') == '{"a": 1}'

    def test_nested_object(self):
        assert _extract_balanced_object('{"a": {"b": 1}}') == '{"a": {"b": 1}}'

    def test_no_object(self):
        assert _extract_balanced_object("no braces") is None

    def test_object_with_surrounding_text(self):
        result = _extract_balanced_object('prefix {"a": 1} suffix')
        assert result == '{"a": 1}'

    def test_brace_in_string(self):
        result = _extract_balanced_object('{"a": "}"}')
        assert result == '{"a": "}"}'

    def test_unbalanced_returns_partial(self):
        # No closing brace — returns None
        assert _extract_balanced_object('{"a": 1') is None


# ─── _normalize_api_key ─────────────────────────────────────────────────────

class TestNormalizeApiKey:
    def test_none_returns_x(self):
        # Without ANTHROPIC_API_KEY env var
        with patch.dict("os.environ", {}, clear=True):
            assert _normalize_api_key(None) == "x"

    def test_empty_string_returns_x(self):
        assert _normalize_api_key("") == "x"

    def test_proxy_managed_returns_x(self):
        assert _normalize_api_key("PROXY_MANAGED") == "x"

    def test_sk_dummy_returns_x(self):
        assert _normalize_api_key("sk-dummy") == "x"

    def test_real_key_passes_through(self):
        assert _normalize_api_key("sk-ant-abc123") == "sk-ant-abc123"

    def test_env_var_fallback(self):
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "sk-from-env"}):
            assert _normalize_api_key(None) == "sk-from-env"


# ─── get_tier_models ────────────────────────────────────────────────────────

class TestGetTierModels:
    def test_default_tiers(self):
        models = get_tier_models()
        assert "haiku" in models
        assert "fable" in models
        assert "sonnet" in models
        assert "opus" in models
        assert models["haiku"] == "claude-haiku-4-5"
        assert models["opus"] == "claude-opus-4-8"

    def test_env_override(self):
        with patch.dict("os.environ", {"FORGE_COUNCIL_MODEL_HAIKU": "custom-haiku"}):
            models = get_tier_models()
            assert models["haiku"] == "custom-haiku"

    def test_config_override(self):
        config = {"providers": {"claude": {"models": {"sonnet": ["custom-sonnet"]}}}}
        models = get_tier_models(config)
        assert models["sonnet"] == "custom-sonnet"


# ─── use_tier_aliases ────────────────────────────────────────────────────────

class TestUseTierAliases:
    """Tier-alias mode: send bare tier names (haiku/fable/sonnet/opus) to
    cc-switch instead of hardcoded Claude version IDs.  This lets the user
    reconfigure models in cc-switch per their subscription without
    ForgeCouncil rejecting on a model the provider doesn't support
    (e.g. Volcengine CodingPlan 404s on claude-fable-5)."""

    def test_auto_detect_cc_switch_proxy(self):
        """The cc-switch default proxy (127.0.0.1:15721) auto-enables alias mode."""
        config = {"proxy_url": "http://127.0.0.1:15721"}
        assert use_tier_aliases(config) is True

    def test_auto_detect_off_for_direct_api(self):
        """A non-cc-switch proxy (e.g. direct api.anthropic.com) uses full IDs."""
        config = {"proxy_url": "https://api.anthropic.com"}
        assert use_tier_aliases(config) is False

    def test_explicit_tier_mode_overrides_auto_detect(self):
        """model_alias_mode: tier forces alias mode even for a non-cc-switch proxy."""
        config = {"proxy_url": "https://api.anthropic.com", "model_alias_mode": "tier"}
        assert use_tier_aliases(config) is True

    def test_explicit_full_id_mode_overrides_cc_switch(self):
        """model_alias_mode: full_id forces full IDs even for the cc-switch proxy."""
        config = {"proxy_url": "http://127.0.0.1:15721", "model_alias_mode": "full_id"}
        assert use_tier_aliases(config) is False


# ─── engine._record_experiences ──────────────────────────────────────────────

class TestRecordExperiences:
    @pytest.mark.asyncio
    async def test_record_experiences_success(self, engine, memory, sample_session):
        engine.memory = memory
        # Add a round with responses
        arch_id = sample_session.members[0].id
        dev_id = sample_session.members[1].id
        sample_session.rounds.append(DiscussionRound(
            round_number=1,
            responses={arch_id: "Architect recommends X", dev_id: "Developer agrees"},
        ))
        sample_session.synthesis = "Agreed on X"

        engine._record_experiences(sample_session)

        # Verify experiences were recorded
        arch_exps = memory.load_for_role(AgentRole.ARCHITECT)
        dev_exps = memory.load_for_role(AgentRole.DEVELOPER)
        assert len(arch_exps) == 1
        assert len(dev_exps) == 1
        assert arch_exps[0].position == "Architect recommends X"
        assert dev_exps[0].position == "Developer agrees"

    @pytest.mark.asyncio
    async def test_record_experiences_skips_errors(self, engine, memory, sample_session):
        engine.memory = memory
        arch_id = sample_session.members[0].id
        dev_id = sample_session.members[1].id
        sample_session.rounds.append(DiscussionRound(
            round_number=1,
            responses={arch_id: "Good response", dev_id: ""},
            errors={dev_id: "API timeout"},
        ))
        sample_session.synthesis = "Partial result"

        engine._record_experiences(sample_session)

        # Only the architect should be recorded
        arch_exps = memory.load_for_role(AgentRole.ARCHITECT)
        dev_exps = memory.load_for_role(AgentRole.DEVELOPER)
        assert len(arch_exps) == 1
        assert len(dev_exps) == 0

    def test_record_experiences_no_rounds(self, engine, memory, sample_session):
        engine.memory = memory
        # No rounds — should not crash
        engine._record_experiences(sample_session)
