"""Model allocation strategy for ForgeCouncil discussions.

This module defines how CC Switch models (opus, sonnet, fable, haiku) are
assigned to council members across roles and discussion rounds.

### Design principles

1. **Not all roles need the strongest model.** A devil's advocate that
   challenges assumptions benefits more from Haiku's speed (more iterations)
   than from Opus's depth (one slower pass).

2. **Rounds escalate.** Round 1 is lightweight exploration (lighter models,
   parallel, cheap). Round 3 is convergence (stronger models, more deliberate).

3. **Synthesizer follows user ceiling.** The final recommendation uses the
   strongest model within the user's --tier ceiling.

4. **Role tier is configurable.** `--tier opus` forces all-Opus. The defaults
   below are the smart allocation, not a hard constraint.
"""

from __future__ import annotations

from forge_council.models import AgentRole, ModelTier

__all__ = [
    "ROLE_TIER_DEFAULT",
    "ROUND_TIER_STRATEGY",
    "SYNTHESIZER_TIER",
    "TIER_LADDER",
    "get_role_tier",
    "get_round_tier",
    "allocate_models",
    "format_allocation",
    "resolve_model_id",
]

# ─── Tier ladder (ascending power) ───────────────────────────────────────────

TIER_LADDER: list[ModelTier] = [
    ModelTier.HAIKU,   # haiku  — fastest, cheapest
    ModelTier.FABLE,   # fable  — balanced
    ModelTier.SONNET,  # sonnet — strong reasoning
    ModelTier.OPUS,    # opus   — deepest reasoning
]

# ─── Role → default tier mapping ─────────────────────────────────────────────
#
# Each role's default model tier reflects its cognitive requirements.
# Key insight: most roles don't need Opus. Opus is reserved for the synthesizer
# and explicit user override. Saving Opus for synthesis gives best cost/quality.

ROLE_TIER_DEFAULT: dict[AgentRole, ModelTier] = {
    AgentRole.ARCHITECT: ModelTier.SONNET,
    AgentRole.DEVELOPER: ModelTier.FABLE,
    AgentRole.SECURITY: ModelTier.SONNET,
    AgentRole.REVIEWER: ModelTier.FABLE,
    AgentRole.DEVOPS: ModelTier.FABLE,
    AgentRole.PRODUCT: ModelTier.FABLE,
    AgentRole.RESEARCHER: ModelTier.SONNET,
    AgentRole.QA: ModelTier.FABLE,
    AgentRole.UX_DESIGNER: ModelTier.HAIKU,
    AgentRole.DATABASE: ModelTier.SONNET,
    AgentRole.ANALYST: ModelTier.SONNET,
    AgentRole.FORENSIC: ModelTier.SONNET,
    AgentRole.DOCUMENTER: ModelTier.HAIKU,
    AgentRole.TALENT: ModelTier.HAIKU,
    AgentRole.HIRING_MGR: ModelTier.HAIKU,
    AgentRole.COMPENSATION: ModelTier.HAIKU,
    AgentRole.EXECUTIVE: ModelTier.SONNET,
    AgentRole.CZECH_LAW: ModelTier.SONNET,
    AgentRole.INDUSTRY: ModelTier.FABLE,
}

# ─── Round → tier escalation ──────────────────────────────────────────────────
# R1: "default" — each role uses its default tier
# R2: "upgrade" — each member upgrades one tier
# R3: "strong"  — everyone gets at least SONNET

ROUND_TIER_STRATEGY: dict[int, str] = {
    1: "default",
    2: "upgrade",
    3: "strong",
}

# Synthesizer tier — the strongest model available (can be overridden by --tier)
SYNTHESIZER_TIER: ModelTier = ModelTier.OPUS


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _upgrade_tier(tier: ModelTier) -> ModelTier:
    idx = TIER_LADDER.index(tier)
    return TIER_LADDER[min(idx + 1, len(TIER_LADDER) - 1)]


def _ensure_min_tier(tier: ModelTier, minimum: ModelTier) -> ModelTier:
    idx = TIER_LADDER.index(tier)
    min_idx = TIER_LADDER.index(minimum)
    return TIER_LADDER[max(idx, min_idx)]


def _clamp_to_ceiling(tier: ModelTier, ceiling: ModelTier | str | None) -> ModelTier:
    """Cap tier at ceiling if ceiling is weaker."""
    if ceiling is None:
        return tier
    if isinstance(ceiling, str):
        ceiling = ModelTier(ceiling)
    tier_idx = TIER_LADDER.index(tier)
    ceiling_idx = TIER_LADDER.index(ceiling)
    return tier if tier_idx <= ceiling_idx else ceiling


# ─── Public API ───────────────────────────────────────────────────────────────

def get_role_tier(role: AgentRole, user_ceiling: ModelTier | str | None = None) -> ModelTier:
    """Get the base model tier for a role, clamped to user ceiling."""
    default = ROLE_TIER_DEFAULT.get(role, ModelTier.FABLE)
    return _clamp_to_ceiling(default, user_ceiling)


def get_round_tier(
    role: AgentRole,
    round_number: int,
    user_ceiling: ModelTier | str | None = None,
) -> ModelTier:
    """Calculate the model tier for a role in a specific round.

    Flow:
    1. Start with role's default tier (clamped to user ceiling)
    2. Apply round escalation (upgrade for R2, min-SONNET for R3)
    3. Clamp final result to user ceiling (hard max)
    """
    base = get_role_tier(role, user_ceiling)

    strategy = ROUND_TIER_STRATEGY.get(round_number, "default")
    if strategy == "upgrade":
        base = _upgrade_tier(base)
    elif strategy == "strong":
        base = _ensure_min_tier(base, ModelTier.SONNET)

    return _clamp_to_ceiling(base, user_ceiling)


def allocate_models(
    roles: list[AgentRole],
    n_rounds: int = 3,
    user_ceiling: ModelTier | str | None = None,
) -> dict[int, dict[AgentRole, ModelTier]]:
    """Allocate model tiers for all roles across all rounds.

    Returns: {round_number: {role: tier}}
    """
    plan: dict[int, dict[AgentRole, ModelTier]] = {}
    for rnd in range(1, n_rounds + 1):
        plan[rnd] = {
            role: get_round_tier(role, rnd, user_ceiling)
            for role in roles
        }
    return plan


def format_allocation(plan: dict[int, dict[AgentRole, ModelTier]]) -> str:
    """Format allocation plan for display to user."""
    lines = ["模型分配方案："]
    for rnd, tiers in sorted(plan.items()):
        role_tiers = ", ".join(f"{r.value}→{t.value}" for r, t in tiers.items())
        lines.append(f"  Round {rnd}: {role_tiers}")
    lines.append(f"  综合: {SYNTHESIZER_TIER.value} (opus)")
    return "\n".join(lines)


# ─── Model ID resolution ──────────────────────────────────────────────────────

# Built-in fallback map — used when no config.yaml overrides exist.
# The canonical source of truth is config.get_tier_models() which reads
# from defaults.yaml / config.yaml / env vars.
_TIER_MODEL_MAP: dict[ModelTier, str] = {
    ModelTier.HAIKU: "claude-haiku-4-5",
    ModelTier.FABLE: "claude-fable-5",
    ModelTier.SONNET: "claude-sonnet-4-6",
    ModelTier.OPUS: "claude-opus-4-8",
}


def resolve_model_id(tier: ModelTier, overrides: dict[ModelTier, str] | None = None) -> str:
    """Resolve a tier to a concrete model ID to send to the proxy / API.

    Resolution order:
      1. Explicit ``overrides`` dict (from engine constructor / ``--model-override``)
      2. Tier-alias mode: when :func:`config.use_tier_aliases` is true (auto-on
         for the cc-switch proxy), return the bare tier name (``"haiku"``,
         ``"fable"``, ``"sonnet"``, ``"opus"``).  cc-switch maps these to
         whatever the user's subscription supports, so ForgeCouncil doesn't
         hardcode a specific Claude version ID that the provider may reject
         (e.g. Volcengine CodingPlan 404s on ``claude-fable-5``).
      3. Config file / env vars via :func:`config.get_tier_models`
      4. Built-in ``_TIER_MODEL_MAP`` fallback (full Claude model IDs)
    """
    if overrides and tier in overrides:
        return overrides[tier]

    # Tier-alias mode: send bare tier names for cc-switch to map per subscription.
    try:
        from forge_council.config import use_tier_aliases
        if use_tier_aliases():
            return tier.value  # "haiku", "fable", "sonnet", "opus"
    except Exception:
        pass  # Config unavailable - fall through to full model IDs

    # Try config layer (reads defaults.yaml / config.yaml / env vars)
    try:
        from forge_council.config import get_tier_models
        tier_models = get_tier_models()
        tier_name = tier.value  # "haiku", "fable", "sonnet", "opus"
        if tier_name in tier_models:
            return tier_models[tier_name]
    except Exception:
        pass  # Config unavailable — fall through to built-in map

    return _TIER_MODEL_MAP.get(tier, _TIER_MODEL_MAP[ModelTier.FABLE])
