"""ForgeCouncil configuration.

Override defaults by editing config.yaml (gitignored) or via environment variables:
  FORGE_COUNCIL_PROXY_URL
  FORGE_COUNCIL_MODEL_FAST
  FORGE_COUNCIL_MODEL_STRONG
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"

# Default proxy endpoint (cc-switch)
DEFAULT_PROXY_URL = "http://127.0.0.1:15721"

# 4-tier model mapping — the primary and only tier system.
# Users can override via config.yaml ``providers.claude.models``
# section or env vars (FORGE_COUNCIL_MODEL_HAIKU, etc.).
DEFAULT_TIER_MODELS: dict[str, str] = {
    "haiku": "claude-haiku-4-5",
    "fable": "claude-fable-5",
    "sonnet": "claude-sonnet-4-6",
    "opus": "claude-opus-4-8",
}

# Module-level config cache: (path, content, mtime)
# Keyed on path as well as mtime — otherwise a same-second replacement (or a
# test patching CONFIG_PATH to a new file with an identical mtime) returns
# stale content from a different file.
_config_cache: tuple[Path, dict[str, Any], float] | None = None


def load_config() -> dict[str, Any]:
    """Load config.yaml if it exists, return empty dict otherwise.

    Result is cached and only re-read when the file's mtime changes.
    """
    global _config_cache
    if not CONFIG_PATH.exists():
        return {}

    try:
        mtime = CONFIG_PATH.stat().st_mtime
    except OSError:
        return {}

    if _config_cache is not None:
        cached_path, cached_content, cached_mtime = _config_cache
        if cached_path == CONFIG_PATH and cached_mtime == mtime:
            return cached_content

    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            content = yaml.safe_load(f) or {}
    except yaml.YAMLError as e:
        logger.error("Failed to parse config.yaml: %s. Using defaults.", e)
        return {}
    except OSError as e:
        logger.error("Failed to read config.yaml: %s. Using defaults.", e)
        return {}

    _config_cache = (CONFIG_PATH, content, mtime)
    return content


def _env_or(key: str, default: str) -> str:
    """Resolve a value: environment variable takes precedence."""
    env_key = f"FORGE_COUNCIL_{key}"
    return os.environ.get(env_key, default)


def get_model(tier: str, config: dict[str, Any] | None = None) -> str:
    """Get model ID for a given tier.

    .. deprecated::
        Use :func:`get_tier_models` instead.  This function supports
        the legacy 2-tier names (fast/strong) for backward compatibility
        but new code should use the 4-tier system.
    """
    # Map legacy 2-tier names to 4-tier equivalents
    tier_map = {"fast": "sonnet", "strong": "opus"}
    tier = tier_map.get(tier, tier)

    env_model = os.environ.get(f"FORGE_COUNCIL_MODEL_{tier.upper()}")
    if env_model:
        return env_model
    tier_models = get_tier_models(config)
    return tier_models.get(tier, DEFAULT_TIER_MODELS.get(tier, "claude-fable-5"))


def get_proxy_url(config: dict[str, Any] | None = None) -> str:
    """Get the API proxy URL (env var > config file > default)."""
    env_url = os.environ.get("FORGE_COUNCIL_PROXY_URL")
    if env_url:
        return env_url
    config = config or load_config()
    return config.get("proxy_url", DEFAULT_PROXY_URL)


def get_role_overrides(config: dict[str, Any] | None = None) -> dict[str, str]:
    """Get per-role model overrides from config."""
    config = config or load_config()
    return config.get("role_overrides", {})


def _normalize_api_key(raw_key: str | None) -> str:
    """Normalize API key for use with the local proxy.

    The cc-switch proxy at 127.0.0.1:15721 accepts any non-empty key
    (or the literal "x") to pass through to the upstream provider.
    Sentinel values like "PROXY_MANAGED", empty string, or "sk-dummy"
    are replaced with "x" so the Anthropic SDK doesn't try to validate
    them as real credentials.
    """
    raw_key = raw_key or os.environ.get("ANTHROPIC_API_KEY", "")
    if raw_key in ("PROXY_MANAGED", "", "sk-dummy"):
        return "x"
    return raw_key


def get_defaults(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Get discussion defaults (rounds, max_members, etc.) from config."""
    config = config or load_config()
    return {
        "default_rounds": config.get("default_rounds", 3),
        "default_max_members": config.get("default_max_members", 8),
        "checkpoint_after_round_1": config.get("checkpoint_after_round_1", False),
        "save_reports": config.get("save_reports", True),
        "report_dir": config.get("report_dir", "output/discussions"),
        "memory_limit": config.get("memory_limit", 3),
    }


# Built-in default council roster, used when config.yaml has no `default_roles`.
DEFAULT_ROSTER: list[str] = ["SystemArchitect", "SoftwareDeveloper", "TheOpponent"]


def get_default_roles(config: dict[str, Any] | None = None) -> list[str]:
    """Get the default discuss roster from config.yaml (set via `config --roles/--add`).

    Falls back to the built-in trio when unset or malformed.
    """
    config = config or load_config()
    roles = config.get("default_roles")
    if isinstance(roles, list) and roles and all(isinstance(r, str) for r in roles):
        return roles
    return list(DEFAULT_ROSTER)


def save_config(data: dict[str, Any]) -> None:
    """Persist config.yaml atomically and invalidate the module cache.

    The write goes through a temp file + atomic replace so a crash mid-write
    cannot leave a truncated config behind.
    """
    global _config_cache
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = CONFIG_PATH.with_name(CONFIG_PATH.name + ".tmp")
    tmp_path.write_text(
        yaml.dump(data, allow_unicode=True, default_flow_style=False, sort_keys=False),
        encoding="utf-8",
    )
    tmp_path.replace(CONFIG_PATH)
    _config_cache = None


def get_tier_models(config: dict[str, Any] | None = None) -> dict[str, str]:
    """Resolve the 4-tier model map from config / env vars / defaults.

    Resolution order (per tier):
      1. Environment variable ``FORGE_COUNCIL_MODEL_<TIER>`` (e.g. ``FORGE_COUNCIL_MODEL_HAIKU``)
      2. ``providers.claude.models`` section in config.yaml
      3. ``DEFAULT_TIER_MODELS`` built-in defaults

    This bridges the gap between ``defaults.yaml`` provider definitions
    and the 4-tier system used by ``model_allocation.py``.
    """
    config = config or load_config()
    result: dict[str, str] = dict(DEFAULT_TIER_MODELS)

    # Merge from config.yaml providers.claude.models
    provider_models = config.get("providers", {}).get("claude", {}).get("models", {})
    for tier_name in ("haiku", "fable", "sonnet", "opus"):
        if tier_name in provider_models:
            models_list = provider_models[tier_name]
            if isinstance(models_list, list) and models_list:
                result[tier_name] = models_list[0]
            elif isinstance(models_list, str):
                result[tier_name] = models_list

    # Environment variables take final precedence
    for tier_name in ("haiku", "fable", "sonnet", "opus"):
        env_val = os.environ.get(f"FORGE_COUNCIL_MODEL_{tier_name.upper()}")
        if env_val:
            result[tier_name] = env_val

    return result


def use_tier_aliases(config: dict[str, Any] | None = None) -> bool:
    """Whether to send bare tier names (``haiku``/``fable``/``sonnet``/``opus``)
    instead of full Claude model IDs to the proxy.

    cc-switch maps bare tier names to whatever the user's current subscription
    supports (via ``ANTHROPIC_DEFAULT_*_MODEL`` env vars).  This lets the user
    reconfigure models in one place (cc-switch) without ForgeCouncil hardcoding
    specific Claude version IDs that may not be supported by every provider -
    e.g. the Volcengine CodingPlan 404s on ``claude-fable-5`` -> ``deepseek-v4-flash``
    with ``UnsupportedModel: The requested model does not support the coding
    plan feature``.

    Resolution order:
      1. ``model_alias_mode`` in config.yaml (``"tier"`` or ``"full_id"``)
      2. Auto-detect: if the proxy URL is the cc-switch default
         (``127.0.0.1:15721``), use tier aliases.
      3. Otherwise (direct Anthropic API or unknown proxy), use full model IDs.
    """
    config = config or load_config()
    mode = config.get("model_alias_mode")
    if mode in ("tier", "full_id"):
        return mode == "tier"
    proxy = get_proxy_url(config)
    return "127.0.0.1:15721" in proxy
