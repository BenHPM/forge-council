"""ForgeCouncil configuration.

Override defaults by editing config.yaml (gitignored) or via environment variables:
  FORGE_COUNCIL_PROXY_URL
  FORGE_COUNCIL_MODEL_FAST
  FORGE_COUNCIL_MODEL_STRONG
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"

# Default proxy endpoint (cc-switch)
DEFAULT_PROXY_URL = "http://127.0.0.1:15721"

# Default model mapping via cc-switch local proxy
DEFAULT_MODELS: dict[str, str] = {
    "fast": "claude-sonnet-4-6",
    "strong": "claude-opus-4-8",
}


def load_config() -> dict[str, Any]:
    """Load config.yaml if it exists, return empty dict otherwise."""
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def _env_or(key: str, default: str) -> str:
    """Resolve a value: environment variable takes precedence."""
    env_key = f"FORGE_COUNCIL_{key}"
    return os.environ.get(env_key, default)


def get_model(tier: str, config: dict[str, Any] | None = None) -> str:
    """Get model ID for a given tier (fast/strong)."""
    config = config or load_config()
    models = config.get("models", {})
    return models.get(tier, DEFAULT_MODELS.get(tier, "claude-sonnet-4-6"))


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
