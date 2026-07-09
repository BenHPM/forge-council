"""ForgeCouncil configuration.

Override defaults by editing config.yaml (gitignored).
"""

from pathlib import Path
from typing import Any

import yaml

CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"

# Default model mapping via cc-switch local proxy
DEFAULT_MODELS: dict[str, str] = {
    "fast": "claude-sonnet-4-6",
    "strong": "claude-opus-4-8",
}

# Default proxy endpoint (cc-switch)
DEFAULT_PROXY_URL = "http://127.0.0.1:15721"

# Available roles with their perspectives
AVAILABLE_ROLES: dict[str, str] = {}


def load_config() -> dict[str, Any]:
    """Load config.yaml if it exists, return empty dict otherwise."""
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def get_model(tier: str, config: dict[str, Any] | None = None) -> str:
    """Get model ID for a given tier (fast/strong)."""
    config = config or load_config()
    models = config.get("models", {})
    return models.get(tier, DEFAULT_MODELS.get(tier, "claude-sonnet-4-6"))


def get_proxy_url(config: dict[str, Any] | None = None) -> str:
    """Get the API proxy URL."""
    config = config or load_config()
    return config.get("proxy_url", DEFAULT_PROXY_URL)
