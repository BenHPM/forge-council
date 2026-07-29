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
    "resolve_data_dir",
    "resolve_db_path",
    "detect_project_name",
]

# Central data root — all projects live under this directory
DEFAULT_DATA_ROOT = Path.home() / ".forge-council" / "projects"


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
    """Sanitize a project name for use as a directory name."""
    # Keep only alphanumeric, hyphens, underscores, dots
    sanitized = "".join(c if c.isalnum() or c in "-_." else "-" for c in name)
    # Collapse consecutive hyphens
    while "--" in sanitized:
        sanitized = sanitized.replace("--", "-")
    # Remove leading/trailing hyphens
    sanitized = sanitized.strip("-")
    # Lowercase for consistency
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
    return path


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
