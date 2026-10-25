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

import hashlib
import logging
import os
import subprocess
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

__all__ = [
    "DEFAULT_DATA_ROOT",
    "GROWTH_DATA_ROOT",
    "resolve_data_dir",
    "resolve_db_path",
    "resolve_growth_db_path",
    "resolve_growth_overrides_path",
    "detect_project_name",
    "detect_project_name_at",
    "project_identity",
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
    remote = _git_remote_url()
    if remote:
        # Extract repo name from various URL formats:
        #   https://github.com/user/repo.git → repo
        #   git@github.com:user/repo.git     → repo
        #   /path/to/repo                    → repo
        name = remote.rstrip("/").split("/")[-1]
        if name.endswith(".git"):
            name = name[:-4]
        if name:
            return _sanitize_name(name)

    # 3. CWD basename — prefer the enclosing git repository's root directory
    #    name so a deep subdirectory (e.g. ``repo/src/module``) does not
    #    mis-detect as project "module" instead of "repo".
    root = _git_repo_root()
    if root is not None:
        return _sanitize_name(root.name)
    return _sanitize_name(Path.cwd().name)


def detect_project_name_at(path: str | Path) -> str:
    """Detect the project name of *path* without changing the process CWD.

    Same resolution order as :func:`detect_project_name` (git origin, then repo
    root, then directory name), but evaluated inside *path*.  Used to warn when
    the reviewed project and the session's data project diverge — e.g. a caller
    ``cd``-ing into the ForgeCouncil repo to run the CLI while reviewing another
    project, which records the discussion under the wrong project.
    """
    target = Path(path)
    if not target.exists():
        return _sanitize_name(target.name)

    remote = _git_output(target, ["git", "remote", "get-url", "origin"])
    if remote:
        name = remote.rstrip("/").split("/")[-1]
        if name.endswith(".git"):
            name = name[:-4]
        if name:
            return _sanitize_name(name)

    root = _git_output(target, ["git", "rev-parse", "--show-toplevel"])
    if root:
        return _sanitize_name(Path(root).name)
    return _sanitize_name(target.resolve().name if target.exists() else target.name)


def _git_output(cwd: str | Path, command: list[str]) -> str | None:
    """Run a git command in *cwd* and return stripped stdout, or None."""
    try:
        result = subprocess.run(
            command,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    if result.returncode == 0:
        return result.stdout.strip() or None
    return None


def _git_remote_url() -> str | None:
    """Return the git ``origin`` remote URL, or None when unavailable.

    The remote URL is the *stable* identity of a project: it survives repo
    renames, moves between directories, clones into a different path, and
    Windows path-casing differences — all of which would change a
    filesystem-path fingerprint (the root cause of BalloonStamp's data being
    mis-isolated into ``balloonstamp-<hash>``).
    """
    try:
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            url = result.stdout.strip()
            if url:
                return url
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass
    return None


def _git_repo_root() -> Path | None:
    """Return the enclosing git repository root, or None when not in a repo.

    Used to derive a stable project origin for fingerprinting and to fix
    deep-subdirectory mis-detection (a repo's data should be keyed by the
    repo root, not the CWD leaf).
    """
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            path = result.stdout.strip()
            if path:
                return Path(path)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass
    return None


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
    # 1. Explicit --data-dir takes absolute precedence (backward compat).
    #    A RELATIVE path is the legacy anti-pattern: it creates a folder inside
    #    the consuming project's working directory (e.g. HOS-Ralph passed
    #    ``--data-dir .forge-council`` → ``<project>/.forge-council``), which
    #    defeats the centralized layout.  It still works, but we warn so the
    #    caller migrates to ``--project <name>`` or an absolute path.
    if data_dir is not None:
        path = Path(data_dir)
        if not path.is_absolute():
            path = Path.cwd() / path
            logger.warning(
                "Relative --data-dir %r resolves to %s - ForgeCouncil data is "
                "centralized under %s. Set FORGE_COUNCIL_PROJECT=<name> to "
                "store there, or pass an absolute --data-dir to keep a custom "
                "location.",
                data_dir, path, DEFAULT_DATA_ROOT,
            )
        path.mkdir(parents=True, exist_ok=True)
        return path

    # 2. Environment variable (same relative-path caveat)
    env_dir = os.environ.get("FORGE_COUNCIL_DATA_DIR", "").strip()
    if env_dir:
        path = Path(env_dir)
        if not path.is_absolute():
            path = Path.cwd() / path
            logger.warning(
                "Relative FORGE_COUNCIL_DATA_DIR=%r resolves to %s - data is "
                "centralized under %s. Use FORGE_COUNCIL_PROJECT=<name> to "
                "store there, or set an absolute path.",
                env_dir, path, DEFAULT_DATA_ROOT,
            )
        path.mkdir(parents=True, exist_ok=True)
        return path

    # 3. Auto-detect: ~/.forge-council/projects/<project-name>/
    explicit_identity = (
        project_name is not None
        or os.environ.get("FORGE_COUNCIL_PROJECT", "").strip() != ""
    )
    if explicit_identity:
        # The caller deliberately named the project — honor it exactly and
        # never redirect (collision detection only applies to auto-detection,
        # where an inferred name can silently collide with a different project).
        name = project_name or _sanitize_name(os.environ.get("FORGE_COUNCIL_PROJECT", ""))
        path = DEFAULT_DATA_ROOT / name
        path.mkdir(parents=True, exist_ok=True)
        origin = _canonical_origin()
        _write_marker(path, name, _compute_fingerprint(origin), origin=origin)
        return path

    return _resolve_auto_project_dir()


def _resolve_auto_project_dir() -> Path:
    """Resolve the data dir for an auto-detected project, with collision checks.

    The inferred project name is a *display* name — the authoritative identity
    is the stable origin (git remote URL, else canonicalized path).  Two
    different projects whose names sanitize to the same directory (e.g. two
    repos both called "backend") would silently share one data dir; the
    fingerprint stored in the ``.project-marker`` detects this and routes the
    second project to a deterministic ``<name>-<hash8>`` directory instead.
    """
    name = detect_project_name()
    original_name = name
    origin = _canonical_origin()
    fingerprint = _compute_fingerprint(origin)
    path = DEFAULT_DATA_ROOT / name

    marker = path / ".project-marker"
    stored_fp = _read_marker_fingerprint(marker) if marker.exists() else None
    stored_origin = _read_marker_origin(marker) if marker.exists() else None

    # The origin is the ground truth of project identity.  A recorded origin
    # that differs from the current one proves the same sanitized name was
    # reused by a different project (rename/clone) → deterministic hash dir.
    if stored_origin is not None and str(stored_origin) != str(origin):
        logger.warning(
            "Project name '%s' already used by a different origin — isolating to '%s-%s' "
            "(collision detection). If this is unexpected, check for a rename/clone.",
            original_name, original_name, fingerprint,
        )
        name = f"{original_name}-{fingerprint}"
        path = DEFAULT_DATA_ROOT / name
        path.mkdir(parents=True, exist_ok=True)
        _write_marker(path, name, fingerprint, origin=origin, redirected_from=original_name)
        return path

    # Same project (origin matches, or the marker is legacy with no origin).
    # A mismatched fingerprint here means the marker predates the
    # stable-origin scheme — `_write_marker` re-keys it in place so data stays
    # in the bare directory instead of being fragmented into `<name>-<hash>`
    # (the BalloonStamp mis-isolation).  We cannot prove a collision from a
    # fingerprint mismatch alone, so trust the name.
    if stored_fp is not None and str(stored_fp) != str(fingerprint):
        if stored_origin is None:
            logger.warning(
                "Project '%s' marker uses the legacy path-based fingerprint — "
                "re-keying to stable origin (git remote) so data stays put.",
                original_name,
            )

    path.mkdir(parents=True, exist_ok=True)
    _write_marker(path, name, fingerprint, origin=origin)
    return path


def _canonical_origin() -> str:
    """Stable project identity string used for fingerprinting.

    Prefers the git ``origin`` remote URL — the same project keeps the same
    fingerprint across directory moves, clones, worktrees, and Windows
    path-casing/slash differences (a filesystem path is NOT stable, which is
    how BalloonStamp's data got mis-isolated).  Falls back to a normalized
    local path (case-normalized on Windows, forward slashes) when the
    directory is not a git repo with an origin remote.
    """
    remote = _git_remote_url()
    if remote:
        return remote
    root = _git_repo_root() or Path.cwd()
    # ``os.path.normcase`` lowercases on Windows (case-insensitive FS) and is a
    # no-op on Linux (case-sensitive FS) — so the same physical directory hashes
    # identically regardless of how the shell spelled the path.
    return os.path.normcase(str(root.resolve())).replace("\\", "/")


def _compute_fingerprint(origin: str | Path) -> str:
    """Short stable hash of a project origin (8 hex chars)."""
    return hashlib.sha256(str(origin).encode("utf-8")).hexdigest()[:8]


_MARKER_FINGERPRINT_PREFIX = "fingerprint="
_MARKER_ORIGIN_PREFIX = "origin="


def _read_marker_fingerprint(marker: Path) -> str | None:
    """Return the fingerprint stored in a .project-marker file, or None."""
    try:
        text = marker.read_text(encoding="utf-8")
    except OSError:
        return None
    for line in text.splitlines():
        if line.startswith(_MARKER_FINGERPRINT_PREFIX):
            return line[len(_MARKER_FINGERPRINT_PREFIX):].strip()
    return None


def _read_marker_origin(marker: Path) -> str | None:
    """Return the origin stored in a .project-marker file, or None."""
    try:
        text = marker.read_text(encoding="utf-8")
    except OSError:
        return None
    for line in text.splitlines():
        if line.startswith(_MARKER_ORIGIN_PREFIX):
            return line[len(_MARKER_ORIGIN_PREFIX):].strip()
    return None


def _write_marker(
    path: Path,
    name: str,
    fingerprint: str,
    origin: str | None = None,
    redirected_from: str | None = None,
) -> None:
    """Write (or backfill) the ownership marker for a data directory.

    The marker records which project owns the directory, the stable origin it
    fingerprints against (git remote URL, else canonicalized path), and that
    origin's fingerprint, so later invocations can detect when the same name
    was reused by a different project.  Pre-origin (legacy path-scheme)
    markers are backfilled in place — they were created by the same resolver,
    so the current origin is authoritative.
    """
    marker = path / ".project-marker"
    if not marker.exists():
        try:
            import socket
            lines = [
                f"project={name}",
                f"created={_now_utc()}",
                f"host={socket.gethostname()}",
            ]
            if origin:
                lines.append(f"origin={origin}")
            lines.append(f"fingerprint={fingerprint}")
            if redirected_from:
                lines.append(f"redirected_from={redirected_from}")
            marker.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError:
            pass  # Non-critical — don't fail if marker can't be written
        return

    # Backfill a missing fingerprint on an existing marker.
    if _read_marker_fingerprint(marker) is None:
        try:
            with marker.open("a", encoding="utf-8") as f:
                f.write(f"{_MARKER_FINGERPRINT_PREFIX}{fingerprint}\n")
        except OSError:
            pass
    elif _read_marker_fingerprint(marker) != fingerprint:
        # The marker carries a fingerprint from the OLD path-based scheme (a
        # legacy marker may or may not have an origin line).  Re-key it to the
        # stable-origin fingerprint so the directory keeps resolving to itself
        # instead of being fragmented into `<name>-<hash>` (BalloonStamp).
        try:
            lines = marker.read_text(encoding="utf-8").splitlines()
            lines = [
                line
                if not line.startswith(_MARKER_FINGERPRINT_PREFIX)
                else f"{_MARKER_FINGERPRINT_PREFIX}{fingerprint}"
                for line in lines
            ]
            marker.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError:
            pass
    # Backfill a missing origin on an existing marker (legacy scheme → stable).
    if origin and _read_marker_origin(marker) is None:
        try:
            with marker.open("a", encoding="utf-8") as f:
                f.write(f"{_MARKER_ORIGIN_PREFIX}{origin}\n")
        except OSError:
            pass


def project_identity() -> dict[str, str]:
    """Describe the current project's resolved identity (for diagnostics).

    Returns the detected name, the stable origin it fingerprints against, the
    fingerprint hash, the resolved data directory, and whether the name
    collided with a different project's data directory.
    """
    name = detect_project_name()
    origin = _canonical_origin()
    fingerprint = _compute_fingerprint(origin)
    data_dir = resolve_data_dir()
    marker = data_dir / ".project-marker"
    collided = False
    if marker.exists() and _read_marker_fingerprint(marker) != fingerprint:
        collided = True
    return {
        "name": name,
        "origin": origin,
        "fingerprint": fingerprint,
        "data_dir": str(data_dir),
        "collision_detected": str(collided).lower(),
    }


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


def resolve_growth_overrides_path() -> Path:
    """Resolve the shared cross-project role-overrides file.

    Evolution (L3) analyzes calibration history that spans all projects (the
    growth DB is shared), so its output — the evolved role prompts — belongs
    in the shared growth root too, not in one project's data dir.  Every
    project invocation then picks up the same evolution, while a project can
    still layer its own ``role_overrides.yaml`` on top.

    Returns:
        Absolute path to ``~/.forge-council/growth/role_overrides.yaml``.
        The directory is created if it does not exist.
    """
    GROWTH_DATA_ROOT.mkdir(parents=True, exist_ok=True)
    return GROWTH_DATA_ROOT / "role_overrides.yaml"
