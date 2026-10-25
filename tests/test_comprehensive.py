"""Comprehensive tests for ForgeCouncil — CLI, engine, models, store, config."""

from __future__ import annotations

import asyncio
import json
import re
import sqlite3
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from click.testing import CliRunner

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from forge_council.cli import cli
from forge_council.config import (
    DEFAULT_TIER_MODELS,
    DEFAULT_PROXY_URL,
    DEFAULT_OUTPUT_BUDGETS,
    build_async_client,
    get_defaults,
    get_output_budgets,
    get_proxy_headers,
    get_proxy_url,
    get_role_overrides,
    load_config,
)
from forge_council.engine import CouncilEngine, ModelTier
from forge_council.json_utils import extract_response_text
from forge_council.scanner import ScannerResult, _basic_scan, _parse_imports, scan_project
from forge_council.models import (
    AgentRole,
    CouncilMember,
    DiscussionRound,
    DiscussionSession,
    MetaReview,
    ModelConfig,
    Provider,
)
from forge_council.store import DiscussionStore


# ─── Helpers ──────────────────────────────────────────────────────────────────

ALIASES: dict[str, AgentRole] = {
    "Arch": AgentRole.ARCHITECT,
    "Architect": AgentRole.ARCHITECT,
    "Dev": AgentRole.DEVELOPER,
    "Developer": AgentRole.DEVELOPER,
    "Reviewer": AgentRole.REVIEWER,
    "Security": AgentRole.SECURITY,
    "DevOps": AgentRole.DEVOPS,
    "Product": AgentRole.PRODUCT,
    "Researcher": AgentRole.RESEARCHER,
    "QA": AgentRole.QA,
}


def _make_session(topic: str, roles: list[str]) -> DiscussionSession:
    engine = CouncilEngine()
    role_enums = [ALIASES.get(r) or AgentRole(r) for r in roles]
    return engine.build_session(topic, role_enums)


# ─── CLI Tests ────────────────────────────────────────────────────────────────

class TestCLI:
    def setup_method(self):
        self.runner = CliRunner()

    def test_version(self):
        result = self.runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert "version" in result.output
        import re
        match = re.search(r'\d+\.\d+\.\d+', result.output)
        assert match is not None

    def test_discuss_default_roles(self):
        """Default roles: SystemArchitect, SoftwareDeveloper, TheOpponent."""
        with patch("forge_council.cli.CouncilEngine") as MockEngine, \
             patch("forge_council.cli._run_discuss_with_progress") as mock_run:
            mock_engine = MockEngine.return_value
            mock_session = DiscussionSession(topic="test topic", members=[], mode="standard")
            mock_engine.build_session.return_value = mock_session
            mock_run.return_value = (mock_session, True)

            result = self.runner.invoke(cli, ["discuss", "test topic", "--json"])
            assert result.exit_code == 0
            args = mock_engine.build_session.call_args
            roles = [r.value for r in args[0][1]]
            assert "SystemArchitect" in roles
            assert "SoftwareDeveloper" in roles
            assert "TheOpponent" in roles

    def test_discuss_custom_roles(self):
        """-r flag parses comma-separated roles."""
        with patch("forge_council.cli.CouncilEngine") as MockEngine, \
             patch("forge_council.cli._run_discuss_with_progress") as mock_run:
            mock_engine = MockEngine.return_value
            mock_session = DiscussionSession(topic="test", members=[], mode="standard")
            mock_engine.build_session.return_value = mock_session
            mock_run.return_value = (mock_session, True)

            result = self.runner.invoke(cli, [
                "discuss", "test",
                "-r", "SecurityArchitect,DevOpsEngineer",
                "--json",
            ])
            assert result.exit_code == 0
            args = mock_engine.build_session.call_args
            roles = [r.value for r in args[0][1]]
            assert roles == ["SecurityArchitect", "DevOpsEngineer"]

    def test_discuss_max_8_roles(self):
        result = self.runner.invoke(cli, [
            "discuss", "test",
            "-r", "SystemArchitect,SoftwareDeveloper,SecurityArchitect,TheOpponent,DevOpsEngineer,ProductManager,WebResearcher,QaTester,CustomRole",
            "--json",
        ])
        assert result.exit_code != 0

    def test_discuss_rounds_option(self):
        with patch("forge_council.cli.CouncilEngine") as MockEngine, \
             patch("forge_council.cli._run_discuss_with_progress") as mock_run:
            mock_engine = MockEngine.return_value
            mock_session = DiscussionSession(topic="test", members=[], mode="standard")
            mock_engine.build_session.return_value = mock_session
            mock_run.return_value = (mock_session, True)

            self.runner.invoke(cli, ["discuss", "test", "-n", "2", "--json"])
            mock_run.assert_called_once()
            call_args = mock_run.call_args
            assert call_args[0][2] == 2  # rounds is 3rd positional arg

    def test_discuss_tier_option(self):
        """-t strong should pass ModelTier.STRONG to build_session."""
        with patch("forge_council.cli.CouncilEngine") as MockEngine, \
             patch("forge_council.cli._run_discuss_with_progress") as mock_run:
            mock_engine = MockEngine.return_value
            mock_session = DiscussionSession(topic="test", members=[], mode="standard")
            mock_engine.build_session.return_value = mock_session
            mock_run.return_value = (mock_session, True)

            result = self.runner.invoke(cli, [
                "discuss", "test", "-t", "strong", "--json"
            ])
            assert result.exit_code == 0
            kwargs = mock_engine.build_session.call_args[1]
            assert kwargs["default_tier"] == ModelTier.STRONG

    def test_config_command(self):
        result = self.runner.invoke(cli, ["config"])
        assert result.exit_code == 0
        assert "SystemArchitect" in result.output

    def test_config_add_rejects_unknown_role(self):
        """config --add must reject an unknown role, not fake a success (F7)."""
        result = self.runner.invoke(cli, ["config", "--add", "CustomRole"])
        assert result.exit_code == 2
        assert "Default roster set" not in result.output  # no fake 'configured' message

    def test_calibrate_no_session(self):
        """calibrate exits with error when session ID not found."""
        with patch("forge_council.cli._get_store") as mock_get:
            mock_store = mock_get.return_value
            mock_store.load.return_value = None
            result = self.runner.invoke(cli, ["calibrate", "--session-id", "nonexistent"])
            assert result.exit_code == 1
            assert "not found" in result.output

    def test_calibrate_no_uncalibrated(self):
        """calibrate exits gracefully when no uncalibrated experiences exist."""
        with patch("forge_council.cli._get_store") as mock_get, \
             patch("forge_council.memory.RoleMemory") as MockMemory:
            mock_store = mock_get.return_value
            mock_session = DiscussionSession(topic="test", members=[], mode="standard", synthesis="result")
            mock_store.load.return_value = mock_session
            mock_mem = MockMemory.return_value
            mock_mem.load_uncalibrated.return_value = []
            result = self.runner.invoke(cli, ["calibrate", "--session-id", "abc"])
            assert result.exit_code == 0
            assert "No uncalibrated" in result.output

    def test_evolve_no_data(self):
        """evolve exits with guidance when insufficient calibration data."""
        with patch("forge_council.cli._make_engine") as mock_make_engine, \
             patch("forge_council.cli.RoleMemory") as MockMemory:
            mock_engine_inst = MagicMock()
            mock_make_engine.return_value = (mock_engine_inst, MagicMock())
            # _async_evolve_role is async — needs AsyncMock for asyncio.run()
            mock_engine_inst._async_evolve_role = AsyncMock(return_value=None)
            mock_mem = MockMemory.return_value
            mock_mem.stats.return_value = {"by_role": {}}
            result = self.runner.invoke(cli, ["evolve", "--role", "SystemArchitect"])
            assert result.exit_code == 0
            assert "Insufficient data" in result.output

    def test_scan_placeholder(self, tmp_path):
        result = self.runner.invoke(cli, ["scan", str(tmp_path)])
        assert result.exit_code == 0
        assert "Scanning" in result.output

    def test_triggered_by_flag_emits_marker(self):
        """--triggered-by should emit FORGE_COUNCIL_TRIGGER= marker."""
        with patch("forge_council.cli.CouncilEngine") as MockEngine, \
             patch("forge_council.cli._run_discuss_with_progress") as mock_run:
            mock_engine = MockEngine.return_value
            mock_session = DiscussionSession(topic="test", members=[], mode="standard")
            mock_engine.build_session.return_value = mock_session
            mock_run.return_value = (mock_session, True)

            result = self.runner.invoke(cli, [
                "discuss", "test", "--triggered-by", "skill", "--json"
            ])
            assert result.exit_code == 0
            assert "FORGE_COUNCIL_TRIGGER=skill" in result.output

    def test_history_empty(self):
        with patch("forge_council.cli._get_store") as mock_get:
            mock_store = mock_get.return_value
            mock_store.list_recent.return_value = []
            result = self.runner.invoke(cli, ["history"])
            assert result.exit_code == 0
            assert "No discussions found" in result.output

    def test_history_lists_recent(self):
        with patch("forge_council.cli._get_store") as mock_get:
            mock_store = mock_get.return_value
            mock_store.list_recent.return_value = [
                {"id": "abc123", "topic": "Test topic", "rounds_count": 3, "created_at": "2026-01-01T00:00:00"},
            ]
            result = self.runner.invoke(cli, ["history"])
            assert result.exit_code == 0
            assert "Test topic" in result.output

    def test_history_show_by_id(self):
        with patch("forge_council.cli._get_store") as mock_get:
            mock_store = mock_get.return_value
            mock_store.load.return_value = DiscussionSession(
                topic="Found topic",
                members=[],
                mode="standard",
                synthesis="Result",
            )
            result = self.runner.invoke(cli, ["history", "--id", "abc123"])
            assert result.exit_code == 0
            assert "Found topic" in result.output

    def test_discuss_output_save(self, tmp_path):
        with patch("forge_council.cli.CouncilEngine") as MockEngine, \
             patch("forge_council.cli._run_discuss_with_progress") as mock_run:
            mock_engine = MockEngine.return_value
            mock_session = DiscussionSession(
                topic="save test",
                members=[CouncilMember(
                    role=AgentRole.ARCHITECT,
                    model=ModelConfig(model_id="claude-sonnet-4-6"),
                    system_prompt="test",
                )],
                mode="standard",
                synthesis="# Synthesis\n\nTest result.",
            )
            mock_engine.build_session.return_value = mock_session
            mock_run.return_value = (mock_session, True)

            out_file = tmp_path / "report.md"
            result = self.runner.invoke(cli, [
                "discuss", "save test",
                "-r", "SystemArchitect",
                "--json",
                "--output", str(out_file),
            ])
            assert result.exit_code == 0
            assert out_file.exists()
            content = out_file.read_text(encoding="utf-8")
            assert "save test" in content
            assert "Synthesis" in content


# ─── Models Tests ─────────────────────────────────────────────────────────────

class TestModels:
    def test_provider_values(self):
        assert Provider.ANTHROPIC == "anthropic"
        assert Provider.OPENAI == "openai"
        assert Provider.GEMINI == "gemini"

    def test_model_tier_values(self):
        assert ModelTier.SONNET.value == "sonnet"
        assert ModelTier.OPUS.value == "opus"
        assert ModelTier.HAIKU.value == "haiku"
        assert ModelTier.FABLE.value == "fable"
        # Backward-compatible aliases
        assert ModelTier.FAST is ModelTier.SONNET
        assert ModelTier.STRONG is ModelTier.OPUS
        # Legacy names still parseable via _missing_
        assert ModelTier("fast") == ModelTier.SONNET
        assert ModelTier("strong") == ModelTier.OPUS

    def test_agent_role_values(self):
        assert AgentRole.ARCHITECT == "SystemArchitect"
        assert AgentRole.DEVELOPER == "SoftwareDeveloper"
        assert AgentRole.REVIEWER == "TheOpponent"
        assert AgentRole.SECURITY == "SecurityArchitect"
        assert AgentRole.DEVOPS == "DevOpsEngineer"
        assert AgentRole.PRODUCT == "ProductManager"
        assert AgentRole.RESEARCHER == "WebResearcher"
        assert AgentRole.QA == "QaTester"

    def test_model_config_defaults(self):
        config = ModelConfig(model_id="claude-sonnet-4-6")
        assert config.model_id == "claude-sonnet-4-6"
        assert config.provider == Provider.ANTHROPIC
        assert config.base_url == "http://127.0.0.1:15721"
        assert config.api_key is None

    def test_model_config_custom(self):
        config = ModelConfig(
            model_id="gpt-4", provider=Provider.OPENAI,
            base_url="http://localhost:8000", api_key="sk-test",
        )
        assert config.provider == Provider.OPENAI

    def test_council_member_creation(self):
        engine = CouncilEngine()
        member = engine.create_member(AgentRole.ARCHITECT, ModelTier.FAST)
        assert member.role == AgentRole.ARCHITECT
        assert "System Architect" in member.system_prompt
        assert len(member.id) == 8

    def test_council_member_unique_ids(self):
        engine = CouncilEngine()
        m1 = engine.create_member(AgentRole.ARCHITECT)
        m2 = engine.create_member(AgentRole.ARCHITECT)
        assert m1.id != m2.id

    def test_discussion_session_defaults(self):
        engine = CouncilEngine()
        session = engine.build_session("Test", [AgentRole.ARCHITECT, AgentRole.DEVELOPER])
        assert session.topic == "Test"
        assert len(session.members) == 2
        assert session.mode == "standard"

    def test_discussion_session_serialization(self):
        engine = CouncilEngine()
        session = engine.build_session("Serialization test", [AgentRole.ARCHITECT])
        session.synthesis = "Test synthesis"
        session.rounds.append(DiscussionRound(round_number=1, responses={"arch": "hello"}))

        data = session.model_dump(mode="json")
        json_str = json.dumps(data)
        restored = DiscussionSession(**json.loads(json_str))
        assert restored.topic == "Serialization test"
        assert restored.synthesis == "Test synthesis"
        assert len(restored.rounds) == 1

    def test_discussion_round(self):
        rnd = DiscussionRound(round_number=1, responses={"a": "b"})
        assert rnd.round_number == 1

    def test_all_roles_have_perspectives(self):
        engine = CouncilEngine()
        for role in AgentRole:
            assert role in engine.ROLE_PERSPECTIVES
            assert len(engine.ROLE_PERSPECTIVES[role]) > 10

    def test_all_roles_have_prompts(self):
        engine = CouncilEngine()
        for role in AgentRole:
            assert role in engine.ROLE_PROMPTS
            assert "{perspective}" in engine.ROLE_PROMPTS[role]

    def test_tier_model_mapping(self):
        from forge_council.model_allocation import resolve_model_id
        # In full_id mode (no cc-switch auto-alias), resolve to full Claude IDs.
        with patch("forge_council.config.use_tier_aliases", return_value=False):
            assert resolve_model_id(ModelTier.SONNET) == "claude-sonnet-4-6"
            assert resolve_model_id(ModelTier.OPUS) == "claude-opus-4-8"
            assert resolve_model_id(ModelTier.HAIKU) == "claude-haiku-4-5"
            assert resolve_model_id(ModelTier.FABLE) == "claude-fable-5"

    def test_tier_model_mapping_alias_mode(self):
        """In tier-alias mode (cc-switch default), resolve to bare tier names
        so cc-switch maps them per the user's subscription - not hardcoded
        Claude version IDs that the provider may reject (Volcengine CodingPlan
        404s on claude-fable-5)."""
        from forge_council.model_allocation import resolve_model_id
        with patch("forge_council.config.use_tier_aliases", return_value=True):
            assert resolve_model_id(ModelTier.SONNET) == "sonnet"
            assert resolve_model_id(ModelTier.OPUS) == "opus"
            assert resolve_model_id(ModelTier.HAIKU) == "haiku"
            assert resolve_model_id(ModelTier.FABLE) == "fable"

    def test_create_member_custom_perspective(self):
        engine = CouncilEngine()
        member = engine.create_member(AgentRole.ARCHITECT, perspective="Custom")
        assert "Custom" in member.system_prompt

    def test_strong_tier_uses_opus(self):
        with patch("forge_council.config.use_tier_aliases", return_value=False):
            engine = CouncilEngine()
            member = engine.create_member(AgentRole.DEVELOPER, ModelTier.STRONG)
            assert member.model.model_id == "claude-opus-4-8"

    def testextract_response_text_from_text_block(self):
        """extract_response_text should extract text from response blocks."""
        mock_block = MagicMock()
        mock_block.text = "Hello world"
        mock_response = MagicMock()
        mock_response.content = [mock_block]
        result = extract_response_text(mock_response)
        assert result == "Hello world"

    def testextract_response_text_from_thinking_block(self):
        """extract_response_text should handle thinking blocks (no .text attr)."""
        class ThinkingBlock:
            thinking = "Hidden reasoning"
            # No .text attribute

        mock_response = MagicMock()
        mock_response.content = [ThinkingBlock()]
        result = extract_response_text(mock_response)
        assert result == "Hidden reasoning"

    def testextract_response_text_prefers_text_over_thinking(self):
        """Thinking is private deliberation; the text block is the answer.

        Concatenating both leaked planning preambles ("The user wants…",
        "Let me draft…") into round context, synthesis, reports and the L1
        experience store — see the 2026-10-24 usage audit.
        """
        class ThinkingBlock:
            thinking = "The user wants a System Architect review. Let me draft."

        class TextBlock:
            text = "Verdict: split the file at its seams."

        mock_response = MagicMock()
        mock_response.content = [ThinkingBlock(), TextBlock()]
        assert extract_response_text(mock_response) == "Verdict: split the file at its seams."

    def testextract_response_text_empty(self):
        """extract_response_text returns '[empty response]' for empty content."""
        mock_response = MagicMock()
        mock_response.content = []
        assert extract_response_text(mock_response) == "[empty response]"


# ─── Engine Tests ─────────────────────────────────────────────────────────────

class TestEngine:
    @pytest.fixture
    def engine(self):
        return CouncilEngine()

    @pytest.mark.asyncio
    async def test_discuss_runs_all_rounds(self, engine):
        async def mock_call(member, prompt, max_tokens=4096, model_override=None):
            return "Mock response from model."

        engine._call_model = mock_call
        # _synthesize/_meta_review bypass _call_model and hit self.client directly —
        # mock them so this unit test stays hermetic (no real proxy calls).
        engine._synthesize = AsyncMock(return_value="Mock synthesis.")
        engine._meta_review = AsyncMock(return_value=None)
        session = engine.build_session("test", [AgentRole.ARCHITECT])
        result = await engine.discuss(session, rounds=2)
        assert len(result.rounds) == 2
        assert result.synthesis != ""

    @pytest.mark.asyncio
    async def test_round_builds_context_from_previous(self, engine):
        prompts_seen = []

        async def tracking_call(member, prompt, max_tokens=4096, model_override=None):
            prompts_seen.append(prompt)
            return "Response"

        engine._call_model = tracking_call
        # Mock summarization so the test doesn't hit the real proxy.
        # The summary includes the original response text so the assertion
        # that "R1" appears in the prompt still holds.
        async def mock_summarize(round_data, members):
            parts = []
            for mid, resp in round_data.responses.items():
                member = next((m for m in members if m.id == mid), None)
                role = member.role.value if member else mid
                parts.append(f"[{role}]: {resp}")
            return "\n\n".join(parts)

        engine._summarize_round = mock_summarize
        session = engine.build_session("test", [AgentRole.ARCHITECT])
        member_id = session.members[0].id
        session.rounds.append(DiscussionRound(round_number=1, responses={member_id: "R1"}))
        await engine._round(session, 2)

        assert len(prompts_seen) == 1
        assert "Previous discussion" in prompts_seen[0]
        assert "R1" in prompts_seen[0]

    @pytest.mark.asyncio
    async def test_summarize_round_uses_haiku_model(self, engine):
        """_summarize_round should call the haiku-tier model for each response."""
        models_seen = []

        async def mock_create(**kwargs):
            models_seen.append(kwargs.get("model"))
            block = MagicMock()
            block.text = f"Summary of: {kwargs['messages'][0]['content'][:30]}"
            response = MagicMock()
            response.content = [block]
            return response

        engine.client.messages.create = mock_create
        session = engine.build_session("test", [AgentRole.ARCHITECT, AgentRole.DEVELOPER])
        arch_id = session.members[0].id
        dev_id = session.members[1].id
        round_data = DiscussionRound(
            round_number=1,
            responses={arch_id: "Architect response", dev_id: "Developer response"},
        )
        result = await engine._summarize_round(round_data, session.members)

        # Should have called haiku model for each non-empty response
        assert len(models_seen) == 2
        from forge_council.model_allocation import resolve_model_id
        haiku_id = resolve_model_id(ModelTier.HAIKU)
        assert all(m == haiku_id for m in models_seen)
        # Result should contain role labels
        assert "SystemArchitect" in result
        assert "SoftwareDeveloper" in result

    @pytest.mark.asyncio
    async def test_summarize_round_truncation_fallback(self, engine):
        """When the model call fails, _summarize_round should fall back to truncation."""
        async def failing_create(**kwargs):
            raise RuntimeError("Model unavailable")

        engine.client.messages.create = failing_create
        session = engine.build_session("test", [AgentRole.ARCHITECT])
        arch_id = session.members[0].id
        long_response = "A" * 500
        round_data = DiscussionRound(
            round_number=1,
            responses={arch_id: long_response},
        )
        result = await engine._summarize_round(round_data, session.members)

        # Should contain truncated text (300 chars + "...")
        assert "SystemArchitect" in result
        assert "A" * 300 in result
        assert "..." in result

    @pytest.mark.asyncio
    async def test_summarize_round_skips_empty_responses(self, engine):
        """_summarize_round should skip members with empty responses."""
        async def mock_create(**kwargs):
            block = MagicMock()
            block.text = "Summary"
            response = MagicMock()
            response.content = [block]
            return response

        engine.client.messages.create = mock_create
        session = engine.build_session("test", [AgentRole.ARCHITECT, AgentRole.DEVELOPER])
        arch_id = session.members[0].id
        dev_id = session.members[1].id
        round_data = DiscussionRound(
            round_number=1,
            responses={arch_id: "Architect response", dev_id: ""},
        )
        result = await engine._summarize_round(round_data, session.members)

        # Only one summary (the non-empty response)
        assert "SystemArchitect" in result
        assert "SoftwareDeveloper" not in result

    @pytest.mark.asyncio
    async def test_round_r1_no_summarization(self, engine):
        """R1 should not use summarization — no previous context exists."""
        prompts_seen = []

        async def tracking_call(member, prompt, max_tokens=4096, model_override=None):
            prompts_seen.append(prompt)
            return "Response"

        engine._call_model = tracking_call
        session = engine.build_session("test", [AgentRole.ARCHITECT])
        await engine._round(session, 1)

        assert len(prompts_seen) == 1
        assert "Previous discussion" not in prompts_seen[0]

    @pytest.mark.asyncio
    async def test_round_r2_uses_summarized_context(self, engine):
        """R2 should inject summarized (not verbatim) previous context."""
        prompts_seen = []
        summarize_called = False

        async def tracking_call(member, prompt, max_tokens=4096, model_override=None):
            prompts_seen.append(prompt)
            return "Response"

        async def mock_summarize(round_data, members):
            nonlocal summarize_called
            summarize_called = True
            return "[SystemArchitect]: Summarized position"

        engine._call_model = tracking_call
        engine._summarize_round = mock_summarize
        session = engine.build_session("test", [AgentRole.ARCHITECT])
        member_id = session.members[0].id
        session.rounds.append(DiscussionRound(round_number=1, responses={member_id: "Full verbatim response"}))
        await engine._round(session, 2)

        assert summarize_called
        assert len(prompts_seen) == 1
        assert "Previous discussion" in prompts_seen[0]
        assert "Summarized position" in prompts_seen[0]
        # Verbatim text should NOT appear (it was summarized away)
        assert "Full verbatim response" not in prompts_seen[0]

    @pytest.mark.asyncio
    async def test_round_error_handling(self, engine):
        """Errors are isolated to round_data.errors, responses are clean."""

        async def failing_call(member, prompt, max_tokens=4096, model_override=None):
            raise RuntimeError("API timeout")

        engine._call_model = failing_call

        # Test 1: single member failure → raises RuntimeError
        session = engine.build_session("test", [AgentRole.ARCHITECT])
        with pytest.raises(RuntimeError, match="All .* members failed"):
            await engine._round(session, 1)

        # Test 2: partial failure — 1 succeeds, 1 fails
        arch_id = session.members[0].id if session.members else "arch"

        async def mixed_call(member, prompt, max_tokens=4096, model_override=None):
            if member.role == AgentRole.ARCHITECT:
                return "Architect says OK"
            raise RuntimeError("Developer timeout")

        engine._call_model = mixed_call
        session2 = engine.build_session("test", [AgentRole.ARCHITECT, AgentRole.DEVELOPER])
        rnd = await engine._round(session2, 1)
        assert len(rnd.responses) == 2
        assert len(rnd.errors) == 1
        # Failed member has empty response; error recorded separately
        assert "[ERROR:" not in str(rnd.responses.values())
        for err in rnd.errors.values():
            assert "timeout" in err

    @pytest.mark.asyncio
    async def test_retry_on_timeout(self, engine):
        """Engine should retry after a timeout, then succeed."""
        call_count = 0

        async def flaky_create(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise asyncio.TimeoutError("timeout")
            mock_resp = MagicMock()
            mock_resp.content = [MagicMock(text="OK")]
            return mock_resp

        engine._call_model = CouncilEngine._call_model.__get__(engine, CouncilEngine)
        engine.max_retries = 3
        engine.timeout = 0.01
        with patch.object(engine.client.messages, "create", side_effect=flaky_create):
            result = await engine._call_model(
                CouncilMember(
                    role=AgentRole.ARCHITECT,
                    model=ModelConfig(model_id="claude-sonnet-4-6"),
                    system_prompt="test",
                ),
                "prompt",
            )
        assert result == "OK"

    @pytest.mark.asyncio
    async def test_retry_exhausted(self, engine):
        """After max retries, the last error should propagate."""
        async def always_fail(*args, **kwargs):
            raise asyncio.TimeoutError("always fails")

        engine._call_model = CouncilEngine._call_model.__get__(engine, CouncilEngine)
        engine.max_retries = 1
        engine.timeout = 0.01
        with patch.object(engine.client.messages, "create", side_effect=always_fail):
            with pytest.raises((TimeoutError, asyncio.TimeoutError)):
                await engine._call_model(
                    CouncilMember(
                        role=AgentRole.ARCHITECT,
                        model=ModelConfig(model_id="claude-sonnet-4-6"),
                        system_prompt="test",
                    ),
                    "prompt",
                )

    @pytest.mark.asyncio
    async def test_discuss_propagates_member_error(self, engine):
        """When all members fail, _round raises RuntimeError."""
        async def fail(member, prompt, max_tokens=4096, model_override=None):
            raise RuntimeError("API down")

        engine._call_model = fail
        session = engine.build_session("test", [AgentRole.ARCHITECT])
        with pytest.raises(RuntimeError, match="API down"):
            await engine._round(session, 1)


# ─── Store Tests ──────────────────────────────────────────────────────────────

class TestStore:
    def test_init_creates_db(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        assert store.db_path.exists()

    def test_init_creates_parent_dirs(self, tmp_path):
        db_path = tmp_path / "nested" / "dirs" / "test.db"
        store = DiscussionStore(db_path=db_path)
        assert db_path.exists()

    def test_save_creates_markdown(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = _make_session("Markdown test", ["Reviewer"])
        session.rounds.append(DiscussionRound(round_number=1, responses={"mock": "review content"}))
        session.synthesis = "Final verdict: approved"

        md_path = store.save(session)
        content = Path(md_path).read_text(encoding="utf-8")
        assert "# Markdown test" in content
        assert "## Round 1" in content
        assert "## Synthesis" in content
        assert "Final verdict: approved" in content

    def test_save_handles_unicode(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = _make_session("Unicode test: 策略引擎", ["SystemArchitect"])
        session.synthesis = "结论：✅ 通过 — 需要重构"
        md_path = store.save(session)
        content = Path(md_path).read_text(encoding="utf-8")
        assert "策略引擎" in content
        assert "✅" in content

    def test_save_multiple_rounds(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = _make_session("Multi-round", ["Arch", "Dev"])
        session.rounds.append(DiscussionRound(round_number=1, responses={"a": "R1"}))
        session.rounds.append(DiscussionRound(round_number=2, responses={"a": "R2"}))
        session.synthesis = "Final"
        store.save(session)

        recent = store.list_recent()
        assert len(recent) == 1
        assert recent[0]["rounds_count"] == 2

    def test_list_recent_empty(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "empty.db")
        assert store.list_recent() == []

    def test_list_recent_ordering(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        for i in range(3):
            session = _make_session(f"Topic {i}", ["Arch"])
            store.save(session)
        recent = store.list_recent(limit=2)
        assert len(recent) == 2

    def test_stats_empty(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "empty.db")
        stats = store.stats()
        assert stats["total"] == 0
        assert stats["today"] == 0

    def test_stats_with_data(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = _make_session("Stats test", ["Arch"])
        store.save(session)
        stats = store.stats()
        assert stats["total"] == 1
        assert stats["today"] == 1

    def test_save_overwrite_existing(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = _make_session("Original", ["Arch"])
        session.synthesis = "Original"
        store.save(session)

        session.synthesis = "Updated"
        store.save(session)
        recent = store.list_recent()
        assert len(recent) == 1

    def test_db_has_correct_schema(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        with sqlite3.connect(store.db_path) as conn:
            tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            names = [t[0] for t in tables]
            assert "discussions" in names
            assert "discussion_rounds" in names


# ─── Store Load Tests ─────────────────────────────────────────────────────────

class TestStoreLoad:
    def test_load_existing_session(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = _make_session("Load test", ["Reviewer"])
        session.rounds.append(DiscussionRound(round_number=1, responses={"r": "resp"}))
        session.synthesis = "Loaded"
        store.save(session)

        loaded = store.load(session.id)
        assert loaded is not None
        assert loaded.topic == "Load test"
        assert loaded.synthesis == "Loaded"
        assert len(loaded.rounds) == 1
        assert loaded.rounds[0].responses["r"] == "resp"

    def test_load_missing_session(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        assert store.load("nonexistent-id") is None

    def test_load_round_trip(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        original = _make_session("Round trip", ["Reviewer", "Architect"])
        original.rounds.append(DiscussionRound(round_number=1, responses={"a": "b"}))
        original.synthesis = "Round trip result"
        store.save(original)

        loaded = store.load(original.id)
        assert loaded.topic == original.topic
        assert loaded.mode == original.mode
        assert len(loaded.members) == len(original.members)
        assert loaded.synthesis == original.synthesis
        assert len(loaded.rounds) == 1


# ─── Config Tests ─────────────────────────────────────────────────────────────

class TestConfig:
    def test_default_models(self):
        assert "haiku" in DEFAULT_TIER_MODELS
        assert "fable" in DEFAULT_TIER_MODELS
        assert "sonnet" in DEFAULT_TIER_MODELS
        assert "opus" in DEFAULT_TIER_MODELS

    def test_default_proxy_url(self):
        assert DEFAULT_PROXY_URL == "http://127.0.0.1:15721"

    def test_get_proxy_url(self):
        assert get_proxy_url() == "http://127.0.0.1:15721"

    def test_load_config_no_file(self):
        with patch("forge_council.config.CONFIG_PATH") as mock_path:
            mock_path.exists.return_value = False
            assert load_config() == {}

    def test_load_config_with_file(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("proxy_url: http://custom:8080\n", encoding="utf-8")
        with patch("forge_council.config.CONFIG_PATH", config_file):
            result = load_config()
            assert result["proxy_url"] == "http://custom:8080"

    # ─── Extra proxy headers ──────────────────────────────────────────────────
    # Some gateways behind cc-switch reject the SDK's requests unless they carry a
    # header the SDK never sends (OpenCode Go wants x-opencode-session; a 400
    # MissingSessionID is what a bare call gets).  The knob is generic on purpose:
    # the wire format is the proxy's business, a missing header is the client's.

    def test_proxy_headers_empty_when_unconfigured(self):
        with patch("forge_council.config.CONFIG_PATH") as mock_path:
            mock_path.exists.return_value = False
            assert get_proxy_headers() == {}

    def test_proxy_headers_read_from_config(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            "proxy_headers:\n  x-opencode-session: a-fixed-value\n", encoding="utf-8"
        )
        with patch("forge_council.config.CONFIG_PATH", config_file):
            assert get_proxy_headers() == {"x-opencode-session": "a-fixed-value"}

    def test_proxy_headers_uuid_placeholder_is_one_id_per_run(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            'proxy_headers:\n  x-session: "{uuid}"\n  x-trace: "run-{uuid}-end"\n',
            encoding="utf-8",
        )
        with patch("forge_council.config.CONFIG_PATH", config_file):
            first = get_proxy_headers()
        assert re.fullmatch(r"[0-9a-f]{32}", first["x-session"])
        # One id shared by every header of one resolution (that is the session),
        # a fresh one for the next client built.
        assert first["x-trace"] == f"run-{first['x-session']}-end"
        with patch("forge_council.config.CONFIG_PATH", config_file):
            assert get_proxy_headers()["x-session"] != first["x-session"]

    def test_proxy_headers_env_overrides_config(self, monkeypatch):
        monkeypatch.setenv("FORGE_COUNCIL_PROXY_HEADERS", "x-one=1,x-two=2")
        assert get_proxy_headers({"proxy_headers": {"x-ignored": "yes"}}) == {
            "x-one": "1",
            "x-two": "2",
        }

    def test_proxy_headers_env_skips_malformed_pairs(self, monkeypatch):
        monkeypatch.setenv(
            "FORGE_COUNCIL_PROXY_HEADERS", "good=1, garbage, =novalue, spaced = v "
        )
        assert get_proxy_headers({}) == {"good": "1", "spaced": "v"}

    def test_proxy_headers_ignores_non_mapping_config(self):
        assert get_proxy_headers({"proxy_headers": ["nope"]}) == {}

    def test_build_async_client_carries_configured_headers(self, monkeypatch):
        monkeypatch.setenv("FORGE_COUNCIL_PROXY_HEADERS", "x-session={uuid}")
        with patch("forge_council.config.AsyncAnthropic") as client_cls:
            build_async_client("http://127.0.0.1:15721", "PROXY_MANAGED")
        kwargs = client_cls.call_args.kwargs
        assert kwargs["base_url"] == "http://127.0.0.1:15721"
        assert kwargs["api_key"] == "x"  # sentinels still normalised
        assert re.fullmatch(r"[0-9a-f]{32}", kwargs["default_headers"]["x-session"])

    # -- report re-render -----------------------------------------------------
# Reports are derived output and no longer travel in the payload, so the
# regeneration path is part of the contract: any stored session must be able to
# produce its report again.

    def test_report_regenerates_from_the_store(self, tmp_path, session_with_rounds):
        from forge_council.store import DiscussionStore

        store = DiscussionStore(db_path=tmp_path / "forge_council.db")
        store.save(session_with_rounds)
        out = tmp_path / "rendered.md"
        result = CliRunner().invoke(cli, ["report", "--id", session_with_rounds.id,
                                          "--data-dir", str(tmp_path), "-o", str(out)])
        assert result.exit_code == 0, result.output
        text = out.read_text(encoding="utf-8")
        assert text.startswith("# ForgeCouncil Discussion Report")
        assert "## Round 1" in text and "## Synthesis" in text
        assert "Agreed on modular monolith approach" in text

    def test_report_without_output_writes_into_reports_dir(self, tmp_path, session_with_rounds):
        from forge_council.store import DiscussionStore

        store = DiscussionStore(db_path=tmp_path / "forge_council.db")
        store.save(session_with_rounds)
        result = CliRunner().invoke(cli, ["report", "--id", session_with_rounds.id,
                                          "--data-dir", str(tmp_path)])
        assert result.exit_code == 0, result.output
        assert len(list((tmp_path / "reports").glob(f"*_{session_with_rounds.id}.md"))) == 1

    def test_report_unknown_id_fails(self, tmp_path):
        result = CliRunner().invoke(cli, ["report", "--id", "doesnotexist",
                                          "--data-dir", str(tmp_path)])
        assert result.exit_code == 1
        assert "not found" in result.output


# -- output ceilings ------------------------------------------------------
    # A ceiling nobody can raise leaves the truncation marker as the only remedy
    # (2026-10-02: 7/7 members and 7/7 summaries hit theirs on one upstream).

    def test_output_budgets_defaults(self):
        assert get_output_budgets({}) == DEFAULT_OUTPUT_BUDGETS

    def test_output_budgets_from_config(self):
        budgets = get_output_budgets({"output_max_tokens": {"member": 8192, "summary": 512}})
        assert budgets["member"] == 8192
        assert budgets["summary"] == 512
        assert budgets["json"] == DEFAULT_OUTPUT_BUDGETS["json"]

    def test_output_budgets_env_overrides_config(self, monkeypatch):
        monkeypatch.setenv("FORGE_COUNCIL_MAX_TOKENS_SUMMARY", "777")
        assert get_output_budgets({"output_max_tokens": {"summary": 512}})["summary"] == 777

    def test_output_budgets_reject_unusable_values(self, monkeypatch):
        monkeypatch.setenv("FORGE_COUNCIL_MAX_TOKENS_MEMBER", "not-a-number")
        budgets = get_output_budgets({"output_max_tokens": {"summary": -5, "json": 10_000_000}})
        assert budgets == DEFAULT_OUTPUT_BUDGETS

    def test_output_budgets_ignore_non_mapping(self):
        assert get_output_budgets({"output_max_tokens": ["nope"]}) == DEFAULT_OUTPUT_BUDGETS

    def test_engine_resolves_budgets_once(self):
        engine = CouncilEngine()
        assert engine.output_budgets["member"] == DEFAULT_OUTPUT_BUDGETS["member"]
        assert engine._truncations == []

    def test_build_async_client_omits_headers_when_unconfigured(self, monkeypatch):
        monkeypatch.delenv("FORGE_COUNCIL_PROXY_HEADERS", raising=False)
        with patch("forge_council.config.AsyncAnthropic") as client_cls, patch(
            "forge_council.config.get_proxy_headers", return_value={}
        ):
            build_async_client("http://127.0.0.1:15721")
        assert "default_headers" not in client_cls.call_args.kwargs


# ─── Config Defaults Tests ────────────────────────────────────────────────────

class TestPublicAPI:
    """Verify the public API surface — everything in __all__ is importable."""

    def test_all_exports_importable(self):
        """Every name in forge_council.__all__ should be importable."""
        import forge_council as fc

        for name in fc.__all__:
            assert hasattr(fc, name), f"Public API missing: {name}"

    def test_version_accessible(self):
        from forge_council import __version__

        parts = __version__.split(".")
        assert len(parts) == 3  # semver format

    def test_version_consistent_across_manifests(self):
        """Every shipped manifest must agree on the version.

        Bumping __init__.py alone ships two version numbers — the drift that
        left plugin.json at 0.4.0 while the module was already 0.5.0.
        """
        import re

        import yaml

        from forge_council import __version__

        root = Path(__file__).resolve().parent.parent
        pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
        module = yaml.safe_load((root / "module.yaml").read_text(encoding="utf-8"))
        plugin = json.loads(
            (root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
        )

        found = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.M)
        assert found, "pyproject.toml has no version field"
        assert found.group(1) == __version__, "pyproject.toml drift"
        assert str(module["version"]) == __version__, "module.yaml drift"
        assert plugin["version"] == __version__, "plugin.json drift"

    def test_engine_importable(self):
        from forge_council import CouncilEngine
        engine = CouncilEngine()
        assert engine is not None

    def test_models_importable(self):
        from forge_council import (
            AgentRole, ModelTier, Provider,
            CouncilMember, DiscussionSession, DiscussionRound, ModelConfig,
        )
        assert AgentRole.ARCHITECT == "SystemArchitect"
        # FAST/STRONG are aliases mapping to sonnet/opus
        assert ModelTier.FAST.value == "sonnet"
        assert ModelTier.STRONG.value == "opus"
        assert ModelTier.SONNET.value == "sonnet"
        assert ModelTier.OPUS.value == "opus"
        assert ModelTier.HAIKU.value == "haiku"
        assert ModelTier.FABLE.value == "fable"
        assert Provider.ANTHROPIC == "anthropic"

    def test_store_importable(self):
        from forge_council import DiscussionStore
        store = DiscussionStore
        assert store is not None

    def test_library_usage_workflow(self):
        """End-to-end: build session → discuss → get synthesis (hermetic)."""
        import asyncio
        from forge_council import CouncilEngine, AgentRole, ModelTier

        engine = CouncilEngine()
        # Hermetic: replace the real AsyncAnthropic client and the
        # direct-client synthesis/meta-review paths so no proxy call is made.
        # The stub must return a response with real content — an empty-content
        # response is now treated as a failed call (see test_call_seam.py).
        stub_block = MagicMock()
        stub_block.text = "A mocked member position."
        stub_response = MagicMock()
        stub_response.content = [stub_block]
        engine.client = MagicMock()
        engine.client.messages = MagicMock()
        engine.client.messages.create = AsyncMock(return_value=stub_response)
        engine._synthesize = AsyncMock(return_value="Mock synthesis.")
        engine._meta_review = AsyncMock(return_value=None)
        session = engine.build_session(
            "Library test topic",
            [AgentRole.ARCHITECT, AgentRole.DEVELOPER],
            default_tier=ModelTier.FAST,
        )

        async def run():
            return await engine.discuss(session, rounds=1)

        result = asyncio.run(run())
        assert result.topic == "Library test topic"
        assert len(result.rounds) == 1
        assert result.synthesis != ""


class TestConfigDefaults:
    def test_get_role_overrides_empty(self):
        assert get_role_overrides() == {}

    def test_get_defaults_values(self):
        defaults = get_defaults()
        assert defaults["default_rounds"] == 3
        assert defaults["default_max_members"] == 8
        assert defaults["save_reports"] is True

    def test_env_var_overrides_proxy(self, monkeypatch):
        monkeypatch.setenv("FORGE_COUNCIL_PROXY_URL", "http://custom:9999")
        assert get_proxy_url({}) == "http://custom:9999"


# ─── Edge Case Tests ──────────────────────────────────────────────────────────

class TestEdgeCases:
    def test_empty_topic(self):
        engine = CouncilEngine()
        session = engine.build_session("", [AgentRole.ARCHITECT])
        assert session.topic == ""

    def test_single_role(self):
        engine = CouncilEngine()
        session = engine.build_session("test", [AgentRole.ARCHITECT])
        assert len(session.members) == 1

    def test_max_roles(self):
        engine = CouncilEngine()
        session = engine.build_session("test", list(AgentRole))
        assert len(session.members) == len(AgentRole)

    def test_special_chars_in_topic(self):
        engine = CouncilEngine()
        topic = "How to handle <script> & 'quotes'?"
        session = engine.build_session(topic, [AgentRole.ARCHITECT])
        assert session.topic == topic

    def test_markdown_safe_topic_filename(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = _make_session("test: <html> & stuff | here", ["Arch"])
        md_path = store.save(session)
        assert "<" not in Path(md_path).name
        assert ">" not in Path(md_path).name
        assert "|" not in Path(md_path).name

    def test_round_with_no_previous(self):
        import asyncio

        async def run():
            engine = CouncilEngine()
            session = engine.build_session("test", [AgentRole.ARCHITECT])
            prompts = []

            async def track_call(member, prompt, max_tokens=4096, model_override=None):
                prompts.append(prompt)
                return "response"

            engine._call_model = track_call
            await engine._round(session, 1)
            assert len(prompts) == 1
            assert "Previous discussion" not in prompts[0]

        asyncio.run(run())


class TestContradictionSignalPrecision:
    """2026-09-09: the contradiction signal fired on nearly every session —
    TheOpponent opposes by design and the synthesizer must always make a call,
    so 'recommend'×'reject' keyword pairs matched constantly (12+ cross-project
    occurrences) and became noise. It must only fire when the synthesis never
    acknowledges the dissent."""

    def _session_with_dissent(self, synthesis: str) -> DiscussionSession:
        engine = CouncilEngine()
        session = engine.build_session("topic", [AgentRole.REVIEWER])
        member = session.members[0]
        session.rounds.append(DiscussionRound(
            round_number=1,
            responses={member.id: "I reject this approach and oppose the rollout."},
        ))
        session.synthesis = synthesis
        # Production attaches the meta-review before signal detection
        session.meta_review = MetaReview()
        self._engine = engine
        return session

    def test_acknowledged_dissent_not_flagged(self):
        session = self._session_with_dissent(
            "## Recommendation\nProceed despite TheOpponent's opposition. We recommend rollout."
        )
        types = [s.signal_type for s in self._engine._detect_signals_intra_session(session)]
        assert "contradiction" not in types

    def test_unacknowledged_dissent_still_flagged(self):
        session = self._session_with_dissent(
            "## Recommendation\nWe recommend immediate adoption with no reservations."
        )
        types = [s.signal_type for s in self._engine._detect_signals_intra_session(session)]
        assert "contradiction" in types

    def test_chinese_acknowledgment_not_flagged(self):
        session = self._session_with_dissent(
            "## 建议\n综合各方意见，已驳回反方关于成本失控的反对意见，建议分阶段推进。"
        )
        types = [s.signal_type for s in self._engine._detect_signals_intra_session(session)]
        assert "contradiction" not in types

