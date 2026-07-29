"""Centralized data directory resolution for ForgeCouncil.

All data lives under a single root (``~/.forge-council/``), organized by
project name.  This eliminates the need for each consuming project to
create and manage its own ``.forge-council/`` directory.

Layout::

    ~/.forge-council/
    ├── projects/
    │   ├── forge-council/forge_council.db
    │   ├── quant/forge_council.db
    │   ├── idiom/forge_council.db
    │   └── ...
    └── config.yaml          (optional global config override)

Resolution order for the data directory:

1. Explicit ``--data-dir`` / ``data_dir`` parameter  (highest priority)
2. Environment variable ``FORGE_COUNCIL_DATA_DIR``
3. Auto-detected from CWD: ``~/.forge-council/projects/<project-name>/``

Project name detection:

1. ``FORGE_COUNCIL_PROJECT`` environment variable
2. Git remote ``origin`` URL — last path component without ``.git``
3. Current working directory name
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

__all__ = [
    "DEFAULT_DATA_ROOT",
    "GROWTH_DATA_ROOT",
    "resolve_data_dir",
    "resolve_db_path",
    "resolve_growth_db_path",
    "detect_project_name",
]

# Central data root — all projects live under this directory
DEFAULT_DATA_ROOT = Path.home() / ".forge-council" / "projects"

# Shared growth root — cross-project role experiences (L1/L2/L3)
GROWTH_DATA_ROOT = Path.home() / ".forge-council" / "growth"


def detect_project_name() -> str:
    """Auto-detect the current project name from the working directory.

    Resolution order:

    1. ``FORGE_COUNCIL_PROJECT`` environment variable
    2. Git remote ``origin`` URL — repo name without ``.git``
    3. Current working directory basename
    """
    # 1. Explicit env var
    env_project = os.environ.get("FORGE_COUNCIL_PROJECT", "").strip()
    if env_project:
        return _sanitize_name(env_project)

    # 2. Git remote origin
    try:
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            remote = result.stdout.strip()
            # Extract repo name from various URL formats:
            #   https://github.com/user/repo.git → repo
            #   git@github.com:user/repo.git     → repo
            #   /path/to/repo                    → repo
            name = remote.rstrip("/").split("/")[-1]
            if name.endswith(".git"):
                name = name[:-4]
            if name:
                return _sanitize_name(name)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass

    # 3. CWD basename
    return _sanitize_name(Path.cwd().name)


def _sanitize_name(name: str) -> str:
    """Sanitize a project name for use as a directory name.

    Lowercases for cross-platform consistency (Windows is case-insensitive,
    Linux is not — lowercasing prevents ``Idiom`` and ``idiom`` from
    creating separate directories on Linux while being the same on Windows).
    """
    # Keep only alphanumeric, hyphens, underscores, dots
    sanitized = "".join(c if c.isalnum() or c in "-_." else "-" for c in name)
    # Collapse consecutive hyphens
    while "--" in sanitized:
        sanitized = sanitized.replace("--", "-")
    # Remove leading/trailing hyphens
    sanitized = sanitized.strip("-")
    # Lowercase for cross-platform consistency
    return sanitized.lower() or "default"


def resolve_data_dir(
    data_dir: str | Path | None = None,
    project_name: str | None = None,
) -> Path:
    """Resolve the data directory for the current project.

    Args:
        data_dir: Explicit data directory (from ``--data-dir`` CLI flag).
            When provided, this is returned as-is (backward compatibility).
        project_name: Explicit project name override. When omitted,
            auto-detected from CWD.

    Returns:
        Absolute path to the data directory.  The directory is created
        if it does not exist.
    """
    # 1. Explicit --data-dir takes absolute precedence (backward compat)
    if data_dir is not None:
        path = Path(data_dir)
        if not path.is_absolute():
            path = Path.cwd() / path
        path.mkdir(parents=True, exist_ok=True)
        return path

    # 2. Environment variable
    env_dir = os.environ.get("FORGE_COUNCIL_DATA_DIR", "").strip()
    if env_dir:
        path = Path(env_dir)
        if not path.is_absolute():
            path = Path.cwd() / path
        path.mkdir(parents=True, exist_ok=True)
        return path

    # 3. Auto-detect: ~/.forge-council/projects/<project-name>/
    name = project_name or detect_project_name()
    path = DEFAULT_DATA_ROOT / name
    path.mkdir(parents=True, exist_ok=True)

    # Write ownership marker on first use — helps detect project name
    # mis-detection and provides a record of when the directory was created.
    marker = path / ".project-marker"
    if not marker.exists():
        try:
            import socket
            marker.write_text(
                f"project={name}\n"
                f"created={_now_utc()}\n"
                f"host={socket.gethostname()}\n",
                encoding="utf-8",
            )
        except OSError:
            pass  # Non-critical — don't fail if marker can't be written

    return path


def _now_utc() -> str:
    """Return current UTC timestamp as ISO format string."""
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def resolve_db_path(
    data_dir: str | Path | None = None,
    project_name: str | None = None,
    db_filename: str = "forge_council.db",
) -> Path:
    """Resolve the full database file path.

    Convenience wrapper around :func:`resolve_data_dir` that appends
    the database filename.

    Args:
        data_dir: Explicit data directory (backward compat).
        project_name: Explicit project name override.
        db_filename: SQLite database filename.

    Returns:
        Absolute path to the database file.
    """
    directory = resolve_data_dir(data_dir, project_name)
    return directory / db_filename


def resolve_growth_db_path(
    db_filename: str = "experiences.db",
) -> Path:
    """Resolve the shared growth database path (cross-project role experiences).

    Role experiences are role attributes, not project attributes — a
    SystemArchitect learns across all projects.  The growth DB lives at
    ``~/.forge-council/growth/experiences.db`` and is shared by every
    project invocation.

    Returns:
        Absolute path to the growth database file.  The directory is
        created if it does not exist.
    """
    GROWTH_DATA_ROOT.mkdir(parents=True, exist_ok=True)
    return GROWTH_DATA_ROOT / db_filename
