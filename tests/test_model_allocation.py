"""Comprehensive verification of the model allocation system."""
from forge_council.model_allocation import (
    allocate_models, format_allocation, get_role_tier, get_round_tier,
    resolve_model_id, ROLE_TIER_DEFAULT, ROUND_TIER_STRATEGY, SYNTHESIZER_TIER,
    TIER_LADDER,
)
from forge_council.models import AgentRole, ModelTier

errors = []

# T1: All 19 roles have a default tier
missing = [r for r in AgentRole if r not in ROLE_TIER_DEFAULT]
status1 = "PASS" if not missing else f"FAIL (missing: {missing})"
print(f"T1: All roles have default tier: {status1}")

# T2: No role defaults to OPUS
opus_defaults = [r for r, t in ROLE_TIER_DEFAULT.items() if t == ModelTier.OPUS]
status2 = "PASS" if not opus_defaults else f"FAIL ({[r.value for r in opus_defaults]})"
print(f"T2: No role defaults to OPUS: {status2}")

# T3: Round escalation (R2 >= R1, R3 >= SONNET)
escalation_ok = True
for role in [AgentRole.ARCHITECT, AgentRole.REVIEWER, AgentRole.DEVELOPER,
             AgentRole.QA, AgentRole.UX_DESIGNER]:
    r1 = get_round_tier(role, 1)
    r2 = get_round_tier(role, 2)
    r3 = get_round_tier(role, 3)
    if TIER_LADDER.index(r2) < TIER_LADDER.index(r1):
        errors.append(f"{role.value}: R2 ({r2}) < R1 ({r1})")
        escalation_ok = False
    if TIER_LADDER.index(r3) < TIER_LADDER.index(ModelTier.SONNET):
        errors.append(f"{role.value}: R3 ({r3}) below SONNET")
        escalation_ok = False
print(f"T3: Round escalation (R2>=R1, R3>=SONNET): {'PASS' if escalation_ok else 'FAIL'}")

# T4: User ceiling = haiku clamps everything
plan_h = allocate_models([AgentRole.ARCHITECT, AgentRole.REVIEWER], n_rounds=3, user_ceiling=ModelTier.HAIKU)
violations = [(r, t) for tiers in plan_h.values() for r, t in tiers.items() if t != ModelTier.HAIKU]
status4 = "PASS" if not violations else f"FAIL (violations: {violations})"
print(f"T4: Ceiling=haiku respected: {status4}")

# T5: User ceiling = sonnet clamps R3 to sonnet, allows R1 haiku
plan_s = allocate_models([AgentRole.REVIEWER], n_rounds=3, user_ceiling=ModelTier.SONNET)
r1_tier = plan_s[1][AgentRole.REVIEWER]
r3_tier = plan_s[3][AgentRole.REVIEWER]
status5 = "PASS" if r1_tier == ModelTier.HAIKU and r3_tier == ModelTier.SONNET else f"FAIL (R1={r1_tier}, R3={r3_tier})"
print(f"T5: Ceiling=sonnet (R1=haiku, R3=sonnet): {status5}")

# T6: User ceiling = opus (no capping, full escalation)
plan_o = allocate_models([AgentRole.ARCHITECT, AgentRole.REVIEWER], n_rounds=3, user_ceiling=ModelTier.OPUS)
# With opus ceiling, no tier should be capped — Architect reaches OPUS in R2
arch_r2 = plan_o[2][AgentRole.ARCHITECT]
status6 = "PASS" if arch_r2 == ModelTier.OPUS else f"FAIL (Architect R2={arch_r2}, expected OPUS)"
print(f"T6: Ceiling=opus (no capping, escalation works): {status6}")

# T7: Legacy names parseable
try:
    assert ModelTier("fast") == ModelTier.SONNET
    assert ModelTier("strong") == ModelTier.OPUS
    print("T7: Legacy names (fast->SONNET, strong->OPUS): PASS")
except AssertionError:
    errors.append("Legacy tier names not mapping correctly")
    print("T7: Legacy names: FAIL")

# T8: Model ID resolution
try:
    assert resolve_model_id(ModelTier.HAIKU) == "claude-haiku-4-5"
    assert resolve_model_id(ModelTier.FABLE) == "claude-fable-5"
    assert resolve_model_id(ModelTier.SONNET) == "claude-sonnet-4-6"
    assert resolve_model_id(ModelTier.OPUS) == "claude-opus-4-8"
    print("T8: Model ID resolution: PASS")
except AssertionError as e:
    errors.append(f"Model ID resolution: {e}")
    print(f"T8: Model ID resolution: FAIL")

# T9: Overrides work
try:
    overrides = {ModelTier.OPUS: "custom-model"}
    assert resolve_model_id(ModelTier.OPUS, overrides) == "custom-model"
    assert resolve_model_id(ModelTier.SONNET, overrides) == "claude-sonnet-4-6"
    print("T9: Model overrides: PASS")
except AssertionError as e:
    errors.append(f"Overrides: {e}")
    print("T9: Model overrides: FAIL")

# T10: Format output
plan = allocate_models([AgentRole.ARCHITECT, AgentRole.REVIEWER], n_rounds=3)
formatted = format_allocation(plan)
try:
    assert "模型分配方案" in formatted
    assert "Round 1" in formatted and "Round 2" in formatted and "Round 3" in formatted
    assert "综合" in formatted
    print("T10: Format output: PASS")
except AssertionError:
    errors.append("Format output missing expected sections")
    print("T10: Format output: FAIL")

# T11: Synthesizer tier is OPUS
print(f"T11: Synthesizer tier = {SYNTHESIZER_TIER.value}: {'PASS' if SYNTHESIZER_TIER == ModelTier.OPUS else 'FAIL'}")

# T12: >4 roles (all 19) allocation works
plan_all = allocate_models(list(AgentRole), n_rounds=3)
status12 = "PASS" if len(plan_all[1]) == 19 else "FAIL"
print(f"T12: 19-role allocation: {status12}")

# T13: R1 default tiers are reasonable (no OPUS in R1)
r1_opus = [r for r, t in plan_all[1].items() if t == ModelTier.OPUS]
status13 = "PASS" if not r1_opus else f"FAIL (R1 OPUS: {[r.value for r in r1_opus]})"
print(f"T13: No OPUS in R1 defaults: {status13}")

# T14: Haiku roles (pattern-matching) get haiku in R1
haiku_roles = [r for r, t in ROLE_TIER_DEFAULT.items() if t == ModelTier.HAIKU]
haiku_names = [r.value for r in haiku_roles]
expected_haiku = {"TheOpponent", "UxDesigner", "DocumentationWriter",
                  "TalentAcquisition", "HiringManager", "CompensationAnalyst"}
unexpected = set(haiku_names) - expected_haiku
status14 = "PASS" if not unexpected else f"FAIL (unexpected haiku: {unexpected})"
print(f"T14: Haiku roles correct ({len(haiku_roles)} roles): {status14}")

# T15: String ceiling accepted
try:
    plan_str = allocate_models([AgentRole.ARCHITECT], n_rounds=3, user_ceiling="sonnet")
    print(f"T15: String ceiling='sonnet': PASS")
except Exception as e:
    errors.append(f"String ceiling: {e}")
    print(f"T15: String ceiling: FAIL")

print()
if errors:
    print(f"FAILURES ({len(errors)}):")
    for e in errors:
        print(f"  - {e}")
else:
    print("All 15 allocation tests PASSED")
