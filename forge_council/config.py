"""ForgeCouncil configuration.

Override defaults by editing config.yaml (gitignored) or via environment variables:
  FORGE_COUNCIL_PROXY_URL
  FORGE_COUNCIL_PROXY_HEADERS
  FORGE_COUNCIL_MODEL_FAST
  FORGE_COUNCIL_MODEL_STRONG
"""

from __future__ import annotations

import logging
import os
import uuid
from pathlib import Path
from typing import Any

import yaml
from anthropic import AsyncAnthropic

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


# Output ceilings (max_tokens) per call class. A ceiling only - billing is actual
# usage, so a generous ceiling costs nothing unless the model actually needs it.
# Configurable because the right ceiling depends on the upstream model.
#
# Raised 2026-10-04: the original 4096/256 turned out to be a *binding* bound,
# not a safety net. Two context-rich reviews (cc-connect ec117ca2e858,
# hos-ralph 6ea178baed0b) truncated 21 and 17 responses respectively - every
# member reply and both round summaries were cut mid-sentence, so round 2
# argued from cut-off summaries. A default that a normal review cannot stay
# under is not a bound, it is a silent tax on every discussion.
#
# Raised again 2026-11-04: 8192/2048 still truncated the two most recent
# context-rich reviews (noteforge 5 responses, quant 2 responses; hos-ralph and
# zmedia also at the ceiling).  Every partial session since 10-04 was a ceiling,
# not an API failure.  Billing is actual usage, so a higher ceiling costs nothing
# unless the model needs it; with the cc-switch proxy's forced thinking block
# sharing the budget, 16k member / 4k summary is the honest floor.
DEFAULT_OUTPUT_BUDGETS: dict[str, int] = {
    "member": 16384,    # one expert's response in one round
    "summary": 4096,    # per-member summary carried into the next round
    "json": 16384,      # synthesis / meta-review / calibration (JSON extraction paths)
}

_OUTPUT_BUDGET_MIN = 16
_OUTPUT_BUDGET_MAX = 200_000


def get_output_budgets(config: dict[str, Any] | None = None) -> dict[str, int]:
    """Resolve output ceilings: env var > config.yaml > default.

    ::

        # config.yaml
        output_max_tokens:
          member: 8192
          summary: 512

    ``FORGE_COUNCIL_MAX_TOKENS_MEMBER`` / ``_SUMMARY`` / ``_JSON`` override the
    file. An unusable value (not a number, or outside 16..200000) falls back to the
    default and says so, rather than sending a nonsense ceiling upstream.
    """
    config = config or load_config()
    configured = config.get("output_max_tokens") or {}
    if not isinstance(configured, dict):
        logger.warning(
            "Ignoring output_max_tokens in config.yaml: expected a mapping, got %s",
            type(configured).__name__,
        )
        configured = {}

    budgets: dict[str, int] = {}
    for key, default in DEFAULT_OUTPUT_BUDGETS.items():
        raw = os.environ.get(f"FORGE_COUNCIL_MAX_TOKENS_{key.upper()}")
        if raw is None:
            raw = configured.get(key, default)
        try:
            value = int(raw)
        except (TypeError, ValueError):
            logger.warning(
                "Ignoring output_max_tokens.%s = %r (not a number); using %d", key, raw, default
            )
            value = default
        if not (_OUTPUT_BUDGET_MIN <= value <= _OUTPUT_BUDGET_MAX):
            logger.warning(
                "Ignoring output_max_tokens.%s = %d (outside %d..%d); using %d",
                key, value, _OUTPUT_BUDGET_MIN, _OUTPUT_BUDGET_MAX, default,
            )
            value = default
        budgets[key] = value
    return budgets


# Placeholder replaced with a fresh uuid4 hex when the headers are resolved.
_SESSION_PLACEHOLDER = "{uuid}"


def _parse_header_spec(spec: str) -> dict[str, str]:
    """Parse "name=value,name2=value2" into a dict, skipping malformed pairs."""
    headers: dict[str, str] = {}
    for pair in spec.split(","):
        pair = pair.strip()
        if not pair:
            continue
        name, sep, value = pair.partition("=")
        if not sep or not name.strip():
            logger.warning(
                "Ignoring malformed header %r (expected name=value) in "
                "FORGE_COUNCIL_PROXY_HEADERS",
                pair,
            )
            continue
        headers[name.strip()] = value.strip()
    return headers


def get_proxy_headers(config: dict[str, Any] | None = None) -> dict[str, str]:
    """Extra request headers to send to the proxy (env var > config file).

    Some gateways in front of the models require a header the Anthropic SDK never
    sends. cc-switch's "OpenCode Go" provider, for example, rejects every request
    with 400 MissingSessionID unless it carries ``x-opencode-session`` - the wire
    *format* is not the problem (cc-switch converts it), so a generic header knob
    is enough and the engine stays protocol-agnostic.

    Config::

        # config.yaml
        proxy_headers:
          x-opencode-session: "{uuid}"

    Or ``FORGE_COUNCIL_PROXY_HEADERS="x-opencode-session={uuid}"``.

    ``{uuid}`` is substituted once per call with a fresh uuid4 hex string, so every
    call made by one process run shares one id - which is what "session" means to
    the upstream. Any other value is passed through verbatim.
    """
    env_spec = os.environ.get("FORGE_COUNCIL_PROXY_HEADERS")
    if env_spec is not None:
        raw: dict[str, str] = _parse_header_spec(env_spec)
    else:
        configured = (config or load_config()).get("proxy_headers") or {}
        if not isinstance(configured, dict):
            logger.warning(
                "Ignoring proxy_headers in config.yaml: expected a mapping, got %s",
                type(configured).__name__,
            )
            return {}
        raw = {str(k): "" if v is None else str(v) for k, v in configured.items()}

    session_id = uuid.uuid4().hex
    return {k: v.replace(_SESSION_PLACEHOLDER, session_id) for k, v in raw.items()}


def build_async_client(
    proxy_url: str | None = None,
    api_key: str | None = None,
) -> AsyncAnthropic:
    """Build the Anthropic client for the local proxy.

    Centralised so every call site (discussion, calibration, evolution) picks up
    the same extra headers from :func:`get_proxy_headers` - a gateway that needs
    one header must not have to be wired into four places.
    """
    kwargs: dict[str, Any] = {
        "api_key": _normalize_api_key(api_key),
        "base_url": proxy_url or get_proxy_url(),
    }
    headers = get_proxy_headers()
    if headers:
        # Sent on every request, including the health probe.
        kwargs["default_headers"] = headers
    return AsyncAnthropic(**kwargs)


def get_defaults(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Get discussion defaults (rounds, max_members, etc.) from config."""
    config = config or load_config()
    return {
        "default_rounds": config.get("default_rounds", 3),
        "default_max_members": config.get("default_max_members", 8),
        "checkpoint_after_round_1": config.get("checkpoint_after_round_1", False),
        "save_reports": config.get("save_reports", True),
        "memory_limit": config.get("memory_limit", 3),
        # Per-model-call timeout.  The old 120s default sat only ~20% above
        # the observed ~100s latency of the current cc-switch provider
        # (2026-11-18: fable 97s / sonnet 113s), so ordinary slow calls were
        # reported as timeouts.  Health-check still fails fast on a dead proxy.
        "timeout_seconds": config.get("timeout_seconds", 180),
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
