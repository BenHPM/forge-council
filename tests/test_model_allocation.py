"""Comprehensive verification of the model allocation system — pytest version."""

from forge_council.model_allocation import (
    allocate_models, format_allocation, get_role_tier, get_round_tier,
    resolve_model_id, ROLE_TIER_DEFAULT, ROUND_TIER_STRATEGY, SYNTHESIZER_TIER,
    TIER_LADDER,
)
from forge_council.models import AgentRole, ModelTier

from unittest.mock import patch


class TestModelAllocation:
    """T1–T15 from the original verification script, now as proper pytest."""

    def test_all_roles_have_default_tier(self):
        """T1: All 19 roles have a default tier."""
        missing = [r for r in AgentRole if r not in ROLE_TIER_DEFAULT]
        assert not missing, f"Missing default tiers for: {missing}"

    def test_no_role_defaults_to_opus(self):
        """T2: No role defaults to OPUS (opus is reserved for synthesizer)."""
        opus_defaults = [r for r, t in ROLE_TIER_DEFAULT.items() if t == ModelTier.OPUS]
        assert not opus_defaults, f"These roles default to OPUS: {[r.value for r in opus_defaults]}"

    def test_round_escalation(self):
        """T3: R2 >= R1, R3 >= SONNET for all checked roles."""
        for role in [AgentRole.ARCHITECT, AgentRole.REVIEWER, AgentRole.DEVELOPER,
                     AgentRole.QA, AgentRole.UX_DESIGNER]:
            r1 = get_round_tier(role, 1)
            r2 = get_round_tier(role, 2)
            r3 = get_round_tier(role, 3)
            assert TIER_LADDER.index(r2) >= TIER_LADDER.index(r1), \
                f"{role.value}: R2 ({r2}) < R1 ({r1})"
            assert TIER_LADDER.index(r3) >= TIER_LADDER.index(ModelTier.SONNET), \
                f"{role.value}: R3 ({r3}) below SONNET"

    def test_ceiling_haiku_clamps_all(self):
        """T4: User ceiling = haiku clamps everything to haiku."""
        plan = allocate_models([AgentRole.ARCHITECT, AgentRole.REVIEWER], n_rounds=3, user_ceiling=ModelTier.HAIKU)
        violations = [(r, t) for tiers in plan.values() for r, t in tiers.items() if t != ModelTier.HAIKU]
        assert not violations, f"Ceiling=haiku violations: {violations}"

    def test_ceiling_sonnet(self):
        """T5: User ceiling = sonnet: REVIEWER (FABLE default) R1=FABLE, R3=SONNET."""
        plan = allocate_models([AgentRole.REVIEWER], n_rounds=3, user_ceiling=ModelTier.SONNET)
        r1 = plan[1][AgentRole.REVIEWER]
        r3 = plan[3][AgentRole.REVIEWER]
        assert r1 == ModelTier.FABLE, f"R1={r1}, expected FABLE"
        assert r3 == ModelTier.SONNET, f"R3={r3}, expected SONNET"

    def test_ceiling_opus_no_capping(self):
        """T6: User ceiling = opus: no capping, full escalation."""
        plan = allocate_models([AgentRole.ARCHITECT, AgentRole.REVIEWER], n_rounds=3, user_ceiling=ModelTier.OPUS)
        arch_r2 = plan[2][AgentRole.ARCHITECT]
        assert arch_r2 == ModelTier.OPUS, f"Architect R2={arch_r2}, expected OPUS"

    def test_legacy_tier_names(self):
        """T7: Legacy names fast->SONNET, strong->OPUS parse correctly."""
        assert ModelTier("fast") == ModelTier.SONNET
        assert ModelTier("strong") == ModelTier.OPUS

    def test_model_id_resolution(self):
        """T8: Each tier resolves to the correct model ID (full_id mode)."""
        with patch("forge_council.config.use_tier_aliases", return_value=False):
            assert resolve_model_id(ModelTier.HAIKU) == "claude-haiku-4-5"
            assert resolve_model_id(ModelTier.FABLE) == "claude-fable-5"
            assert resolve_model_id(ModelTier.SONNET) == "claude-sonnet-4-6"
            assert resolve_model_id(ModelTier.OPUS) == "claude-opus-4-8"

    def test_model_overrides(self):
        """T9: Explicit overrides take precedence over defaults."""
        overrides = {ModelTier.OPUS: "custom-model"}
        assert resolve_model_id(ModelTier.OPUS, overrides) == "custom-model"
        with patch("forge_council.config.use_tier_aliases", return_value=False):
            assert resolve_model_id(ModelTier.SONNET, overrides) == "claude-sonnet-4-6"

    def test_format_allocation(self):
        """T10: Format output contains expected sections."""
        plan = allocate_models([AgentRole.ARCHITECT, AgentRole.REVIEWER], n_rounds=3)
        formatted = format_allocation(plan)
        assert "模型分配方案" in formatted
        assert "Round 1" in formatted
        assert "Round 2" in formatted
        assert "Round 3" in formatted
        assert "综合" in formatted

    def test_synthesizer_tier_is_opus(self):
        """T11: Synthesizer tier is OPUS."""
        assert SYNTHESIZER_TIER == ModelTier.OPUS

    def test_all_19_roles_allocation(self):
        """T12: Allocation works with all 19 roles."""
        plan = allocate_models(list(AgentRole), n_rounds=3)
        assert len(plan[1]) == len(AgentRole)

    def test_no_opus_in_r1(self):
        """T13: No role gets OPUS in R1 defaults."""
        plan = allocate_models(list(AgentRole), n_rounds=3)
        r1_opus = [r for r, t in plan[1].items() if t == ModelTier.OPUS]
        assert not r1_opus, f"R1 OPUS: {[r.value for r in r1_opus]}"

    def test_haiku_roles_correct(self):
        """T14: Haiku roles are exactly the expected set (TheOpponent promoted to FABLE)."""
        haiku_roles = [r for r, t in ROLE_TIER_DEFAULT.items() if t == ModelTier.HAIKU]
        haiku_names = {r.value for r in haiku_roles}
        expected = {"UxDesigner", "DocumentationWriter",
                    "TalentAcquisition", "HiringManager", "CompensationAnalyst"}
        assert haiku_names == expected, f"Haiku roles mismatch: got {haiku_names}, expected {expected}"

    def test_string_ceiling_accepted(self):
        """T15: String ceiling value (e.g. 'sonnet') is accepted."""
        plan = allocate_models([AgentRole.ARCHITECT], n_rounds=3, user_ceiling="sonnet")
        assert plan  # Should not raise


class TestBuildSessionTierSemantics:
    """build_session must honor -t as a flat override, and fall back to the
    smart escalation plan when no -t is given (2026-08-13 -t fix, refined)."""

    def _engine(self):
        from forge_council.engine import CouncilEngine
        return CouncilEngine()

    def test_explicit_tier_overrides_all_rounds(self):
        """-t strong: every role in every round gets that tier — cross-tier
        comparisons must actually run at the requested tier."""
        session = self._engine().build_session(
            "topic", [AgentRole.ARCHITECT, AgentRole.DEVELOPER],
            default_tier=ModelTier.STRONG,
        )
        for rnd in ("1", "2", "3"):
            tiers = set(session.model_allocation[rnd].values())
            assert tiers == {"opus"}, f"round {rnd} tiers: {tiers}"

    def test_no_tier_uses_smart_escalation(self):
        """default_tier=None: R1 role defaults, R2 upgrade, R3 >= SONNET —
        the documented smart allocation must survive the -t fix."""
        session = self._engine().build_session(
            "topic", [AgentRole.ARCHITECT, AgentRole.DEVELOPER],
            default_tier=None,
        )
        arch, dev = AgentRole.ARCHITECT.value, AgentRole.DEVELOPER.value
        assert session.model_allocation["1"][arch] == "sonnet"
        assert session.model_allocation["1"][dev] == "fable"
        # R2: one-tier upgrade
        assert session.model_allocation["2"][dev] == "sonnet"
        assert TIER_LADDER.index(ModelTier(session.model_allocation["2"][arch])) \
            > TIER_LADDER.index(ModelTier(session.model_allocation["1"][arch]))
        # R3: everyone at least SONNET
        for role_tier in session.model_allocation["3"].values():
            assert TIER_LADDER.index(ModelTier(role_tier)) >= TIER_LADDER.index(ModelTier.SONNET)

    def test_no_tier_members_created_at_r1_tier(self):
        """With smart allocation, member models match their R1 plan tier."""
        engine = self._engine()
        session = engine.build_session(
            "topic", [AgentRole.DEVELOPER], default_tier=None,
        )
        expected = resolve_model_id(ModelTier.FABLE, engine.model_overrides)
        assert session.members[0].model.model_id == expected
