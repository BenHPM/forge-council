"""ForgeCouncil CLI — Multi-model council for technical decisions."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Sequence

import click
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text

from forge_council.calibration import calibrate_session
from forge_council.config import get_default_roles, get_defaults, get_proxy_url
from forge_council.data_dir import (
    DEFAULT_DATA_ROOT,
    detect_project_name,
    detect_project_name_at,
    resolve_data_dir,
    resolve_db_path,
    resolve_growth_overrides_path,
)
from forge_council.data_quality import (
    derive_experience_text,
    derive_legacy_experience_text,
    looks_like_heading_position,
    looks_like_planning,
    looks_like_test_topic,
    looks_like_thinking,
    repair_bare_label_experience,
)
from forge_council.engine import CouncilEngine, ModelTier
from forge_council.evolution import (
    MAX_PERSPECTIVE_CHARS,
    MAX_PROMPT_CHARS,
    EvolutionReport,
    EvolutionWriter,
)
from forge_council.members import auto_select_roster
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, DiscussionSession
from forge_council.store import DiscussionStore

# Force UTF-8 output regardless of system encoding (Windows GBK, etc.).
# Without this, any non-ASCII character (Chinese topic, special symbols,
# box-drawing borders) triggers UnicodeEncodeError when Rich writes to stdout.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]

console = Console()
logger = logging.getLogger(__name__)


# ─── Helpers ──────────────────────────────────────────────────────────────────


def _get_store(data_dir: str | None = None) -> DiscussionStore:
    """Get or create a DiscussionStore for the given data directory.

    Uses the centralized ``data_dir.resolve_data_dir()`` when no explicit
    ``data_dir`` is provided, so data goes to
    ``~/.forge-council/projects/<project-name>/`` by default.
    """
    resolved = resolve_data_dir(data_dir)
    db_path = resolved / "forge_council.db"
    return DiscussionStore(db_path=db_path)


def _make_engine(data_dir: str | None = None) -> tuple[CouncilEngine, RoleMemory]:
    """Create engine + memory.

    The engine uses the project-scoped DiscussionStore for session
    persistence.  The memory (RoleMemory) uses the shared cross-project
    growth database so L1/L2/L3 can aggregate across all projects.
    """
    defaults = get_defaults()
    proxy_url = get_proxy_url()
    resolved = resolve_data_dir(data_dir)
    memory = RoleMemory()  # Shared cross-project growth DB
    engine = CouncilEngine(
        proxy_url=proxy_url,
        memory=memory,
        memory_limit=defaults.get("memory_limit", 3),
        timeout=int(defaults.get("timeout_seconds", 180)),
        # L1 experiences must be tagged with the project whose store the
        # session lands in — the resolved dir's name round-trips through
        # resolve_data_dir(project_name=...) for L2 batch calibration.
        project_name=resolved.name,
    )
    return engine, memory


# ─── Auto-context from project files ──────────────────────────────────────────

# Maximum bytes to read per file (controls context size sent to experts)
_MAX_FILE_BYTES = 8_000  # ~8KB per file, enough for key code sections

# Total context size limit (all files combined) — prevents sending megabytes
_MAX_TOTAL_BYTES = 100_000  # 100KB total

# File patterns to collect, organized by type
# Each entry: (glob_pattern, label, max_files)
_CONTEXT_GATHERERS: list[tuple[str, str, int]] = [
    # Project config
    ("**/pyproject.toml", "构建配置", 1),
    ("**/setup.py", "构建配置", 1),
    ("**/setup.cfg", "构建配置", 1),
    ("**/package.json", "项目配置", 1),
    ("**/CLAUDE.md", "项目指令", 1),
    # Entry points
    ("**/main.py", "入口文件", 1),
    ("**/__main__.py", "入口文件", 1),
    ("**/index.{ts,js}", "入口文件", 1),
    ("**/app.{ts,js,py}", "入口文件", 1),
    # Core modules
    ("**/engine.{py,ts,js}", "核心引擎", 1),
    ("**/config.{py,ts,js,json}", "配置文件", 2),
    ("**/models.{py,ts,js}", "数据模型", 1),
    # Key implementation
    ("**/strategies/**/*.{py,ts,js}", "策略模块", 2),
    ("**/services/**/*.{py,ts,js}", "服务层", 2),
    ("**/factors/**/*.{py,ts,js}", "因子模块", 2),
    ("**/backtest*.{py,ts,js}", "回测引擎", 1),
    ("**/*_test.{py,ts,js}", "测试文件", 1),
    # Architecture files
    ("**/SPECS/*.md", "规格文档", 3),
    ("**/docs/**/*.md", "文档", 3),
    ("**/src/**/*.{ts,js}", "源码", 4),
]

# Sensitive file names — never include these in context sent to external APIs.
# These files contain secrets, keys, tokens, or credentials.
_SENSITIVE_FILES: set[str] = {
    # Env files with secrets
    ".env", ".env.local", ".env.production", ".env.staging", ".env.test",
    ".envrc", ".flaskenv", ".djangoenv",
    # Private key file names
    "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa",
    # Cloud/container credentials
    "credentials.json", "service_account.json", "application_default_credentials.json",
    "kubeconfig", "kubelet.conf",
    # Tool credentials
    ".npmrc", ".pypirc", ".netrc", ".git-credentials",
    ".s3cfg",
    # Other secret files
    "htpasswd", ".htpasswd",
}

# Sensitive file extensions — glob patterns checked against relative path
_SENSITIVE_EXTS: tuple[str, ...] = (".pem", ".key", ".p12", ".pfx", ".secret", ".token")

# Maximum files to collect (keeps context manageable for LLM)
_MAX_FILES = 20


def _is_sensitive(filepath: Path, root: Path) -> bool:
    """Check if a file matches sensitive file patterns."""
    try:
        rel_path = filepath.relative_to(root)
        name = rel_path.name
    except ValueError:
        return True  # Outside root → treat as sensitive
    # Check exact name matches
    if name in _SENSITIVE_FILES:
        return True
    # Check sensitive extensions against the relative path
    for ext in _SENSITIVE_EXTS:
        if rel_path.name.endswith(ext):
            return True
    return False


def _is_safe_within_root(filepath: Path, root: Path) -> bool:
    """Verify that filepath is within root (no path traversal)."""
    try:
        filepath.resolve().relative_to(root)
        return True
    except ValueError:
        return False


# Excluded directories for context collection
# These are automatically excluded — no user configuration needed.
# ForgeCouncil infers project boundaries from directory structure,
# git metadata, and naming conventions rather than requiring the
# calling project to contain ForgeCouncil-specific files.
_CONTEXT_EXCLUDE_DIRS = frozenset({
    # Tier 1: build artifacts, caches, env dirs (never source code)
    "node_modules", "__pycache__", ".git", "venv", ".venv",
    "dist", "build", ".tox", ".mypy_cache", ".pytest_cache",
    # Tier 2: third-party / vendor code — not written by the project team
    "vendor", "third_party", "external", "3rdparty", "deps",
    "submodules", "vendored",
    # Tier 3: archive / dead code — not actively maintained
    "_archive", "archive", "archived", "_deprecated", "deprecated",
    "legacy", "old", "backup", "_backup",
    # Tier 4: generated output — not source code
    "output", "outputs", "results", "logs", ".cache",
})

# Directories that indicate a third-party package (shown with [vendor] tag)
_VENDOR_DIR_NAMES = frozenset({
    "vendor", "third_party", "external", "3rdparty", "deps",
    "submodules", "vendored",
})

# Directories that indicate archived/dead code (shown with [archived] tag)
_ARCHIVE_DIR_NAMES = frozenset({
    "_archive", "archive", "archived", "_deprecated", "deprecated",
    "legacy", "old", "backup", "_backup",
})

# Skill-initiated discussions (--triggered-by skill) get this whole-discussion
# deadline by default.  It replaces the old 30-minute *operational* timeout
# with an *architectural* one: on expiry the engine stops cleanly, synthesizes
# from the rounds that completed, and marks the session partial — it is never
# killed externally.  Explicit --discussion-timeout 0 opts back into unbounded.
SKILL_DISCUSSION_TIMEOUT = 1800  # seconds (30 min)


def _parse_git_submodules(root: Path) -> set[str]:
    """Parse .gitmodules to extract submodule directory names.

    Returns a set of top-level directory names that are git submodules,
    e.g. {"FinRL", "qlib", "vendor/tdx-api"} → {"FinRL", "qlib", "vendor"}.
    """
    gitmodules_path = root / ".gitmodules"
    if not gitmodules_path.exists():
        return set()

    submodule_dirs: set[str] = set()
    try:
        content = gitmodules_path.read_text(encoding="utf-8", errors="replace")
        for line in content.splitlines():
            line = line.strip()
            if line.startswith("path = "):
                rel_path = line[len("path = "):].strip()
                # Take the first component of the path
                # e.g. "vendor/tdx-api" → "vendor", "FinRL" → "FinRL"
                first_part = rel_path.split("/")[0]
                if first_part:
                    submodule_dirs.add(first_part)
    except OSError:
        pass

    return submodule_dirs


def _should_exclude(filepath: Path, root: Path, submodule_dirs: set[str] | None = None,
                     extra_excludes: set[str] | None = None) -> bool:
    """Check if a filepath should be excluded from context collection.

    Resolution order (all automatic — no user config files needed):
      1. Hardcoded _CONTEXT_EXCLUDE_DIRS (vendor, archive, build, etc.)
      2. --exclude CLI option (extra_excludes)
      3. Git submodules (parsed from .gitmodules — project's own file)
      4. Nested project detection (sub-directory has its own .git or pyproject.toml
         and is not the project root — indicates a vendored/submodule dependency)
    """
    rel = filepath.relative_to(root)
    parts = set(rel.parts)
    # Step 1: hardcoded exclusions
    if parts & _CONTEXT_EXCLUDE_DIRS:
        return True
    # Step 2: --exclude CLI option
    if extra_excludes and parts & extra_excludes:
        return True
    # Step 3: git submodules
    if submodule_dirs and parts & submodule_dirs:
        return True
    # Step 4: nested project detection — a subdirectory has its own .git/
    # or pyproject.toml, indicating it's a separate project (vendor/submodule)
    # that happens to live inside this project tree.
    # Check each intermediate directory for independence markers.
    rel_parts = rel.parts
    if len(rel_parts) > 1:
        # Walk up from the deepest parent to the shallowest
        for i in range(len(rel_parts) - 1):
            parent = root
            for j in range(i + 1):
                parent = parent / rel_parts[j]
            if _is_nested_project(parent, root):
                return True
    return False


def _is_nested_project(directory: Path, root: Path) -> bool:
    """Check if a directory appears to be an independent project nested inside root.

    Heuristics (any one is sufficient):
      - Has its own .git/ directory (submodule or vendored git repo)
      - Has pyproject.toml/setup.py AND is not the project root
      - Has .git directory (not a file — file means worktree, dir means clone)
    """
    if directory == root:
        return False

    # .git/ directory inside a subdirectory → almost certainly a submodule
    if (directory / ".git").is_dir():
        return True

    # pyproject.toml in a subdirectory that's not the root → likely a vendored package
    # Exception: the root itself always has pyproject.toml, so skip that
    if (directory / "pyproject.toml").exists() and directory != root:
        return True

    return False


# One pruned walk, not one recursive glob per gatherer.  The old code called
# ``root.glob("**/...")`` for every pattern and applied exclusions only after
# a file matched, so a 6.5 GB tree (HOS-Ralph, 2026-11-18) was re-walked ~20
# times and never finished.  The walk below prunes excluded directories before
# descending and stops at a hard budget; the prompt itself stays capped by
# _MAX_FILES / _MAX_TOTAL_BYTES regardless of tree size.
_MAX_SCAN_DIRS = 20_000
_MAX_SCAN_SECONDS = 15.0
_SCAN_NOTICE_AFTER_SECONDS = 5.0


def _expand_braces(pattern: str) -> list[str]:
    """Expand ``{a,b}`` alternation — pathlib.glob has no brace support.

    Several gatherer patterns use braces (``**/index.{ts,js}``); without this
    they silently matched nothing.
    """
    match = re.search(r"\{([^{}]+)\}", pattern)
    if not match:
        return [pattern]
    prefix, body, suffix = pattern[:match.start()], match.group(1), pattern[match.end():]
    expanded: list[str] = []
    for option in body.split(","):
        expanded.extend(_expand_braces(f"{prefix}{option}{suffix}"))
    return expanded


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Translate a gatherer glob with pathlib-glob semantics.

    ``**`` matches zero or more whole segments (so ``**/main.py`` matches a
    root-level ``main.py``); ``*`` and ``?`` never cross ``/``.
    """
    parts: list[str] = []
    for segment in pattern.split("/"):
        if segment == "**":
            parts.append("(?:[^/]+/)*")
        else:
            translated = re.escape(segment).replace(r"\*", "[^/]*").replace(r"\?", "[^/]")
            parts.append(translated + "/")
    regex = "".join(parts)
    if regex.endswith("/"):
        regex = regex[:-1]
    return re.compile(f"^{regex}$")


def _walk_project_files(
    root: Path,
    extra_excludes: set[str],
    submodule_dirs: set[str],
) -> tuple[list[str], dict[str, Any]]:
    """Walk the tree once, pruning excluded directories before descending.

    Pruning happens on ``dirnames`` in place, so excluded trees are never
    traversed — the difference between a bounded scan and an unbounded one on
    a multi-GB project.  A hard dir/time budget keeps a pathological tree from
    hanging the CLI; when it trips, the caller is told the context is
    incomplete instead of waiting forever.
    """
    files: list[str] = []
    started = time.monotonic()
    last_notice = started
    visited = 0
    budget_hit = False

    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current = Path(dirpath)
        rel_dir = current.relative_to(root)
        kept: list[str] = []
        for name in sorted(dirnames):
            child = current / name
            if name.startswith("."):
                continue
            if name in _CONTEXT_EXCLUDE_DIRS:
                continue
            if name in extra_excludes:
                continue
            if rel_dir == Path(".") and name in submodule_dirs:
                continue
            if child.is_symlink():
                continue
            if _is_nested_project(child, root):
                continue
            kept.append(name)
        dirnames[:] = kept

        visited += 1
        elapsed = time.monotonic() - started
        if elapsed >= _SCAN_NOTICE_AFTER_SECONDS and time.monotonic() - last_notice >= _SCAN_NOTICE_AFTER_SECONDS:
            print(
                f"[forge-council] still scanning {root} — {visited} dirs, {elapsed:.0f}s ...",
                file=sys.stderr, flush=True,
            )
            last_notice = time.monotonic()
        if visited > _MAX_SCAN_DIRS or elapsed > _MAX_SCAN_SECONDS:
            budget_hit = True
            print(
                f"[forge-council] scan budget reached ({visited} dirs, {elapsed:.1f}s) — "
                f"context may be incomplete; narrow --project or add --exclude",
                file=sys.stderr, flush=True,
            )
            break
        for name in filenames:
            files.append((rel_dir / name).as_posix())

    return files, {
        "dirs": visited,
        "seconds": time.monotonic() - started,
        "budget_hit": budget_hit,
    }


def _collect_project_context(
    project_path: str,
    extra_excludes: set[str] | None = None,
    include_patterns: Sequence[str] | None = None,
) -> str:
    """Collect code context from a project directory for ForgeCouncil experts.

    Reads key files (entry points, configs, core modules) and returns
    a structured summary that gets injected into the discussion topic.

    Security: All file paths are resolved and verified to be within the
    project root. Common non-source directories (node_modules, .git, etc.)
    are excluded. Sensitive files (keys, tokens, .env) are never included.

    Exclusion layers (all automatic — no user config files needed):
      1. Hardcoded _CONTEXT_EXCLUDE_DIRS (vendor, archive, build, etc.)
      2. --exclude CLI option (extra_excludes)
      3. Git submodules (parsed from .gitmodules — project's own file)
      4. Nested project detection (sub-dir has own .git or pyproject.toml)

    ``include_patterns`` (repeatable ``--include``) are matched first and are
    *not* counted against the 20-file auto-gather budget: they are an explicit
    request.  They still count toward ``_MAX_TOTAL_BYTES`` (and the per-file
    8KB cap), and the same safety/exclusion checks apply.  A pattern that
    matches nothing warns on stderr instead of failing the discussion.

    Token cost is bounded by _MAX_FILES / _MAX_TOTAL_BYTES; a large tree costs
    scan time, not tokens.  The walk budget turns the former into a warning
    instead of an apparent hang.
    """
    root = Path(project_path).resolve()
    if not root.is_dir():
        return ""

    extra_excludes = set(extra_excludes or ())
    submodule_dirs = _parse_git_submodules(root)

    # Normalize include patterns once.  Backslashes are accepted because the
    # caller may paste a Windows path; matching is against root-relative paths.
    include_regexes: list[re.Pattern[str]] = []
    include_specs: list[str] = []
    for raw in include_patterns or ():
        for part in str(raw).split(","):
            part = part.strip().replace("\\", "/").strip("/")
            if part.startswith("./"):
                part = part[2:]
            if not part:
                continue
            include_specs.append(part)
            include_regexes.extend(_glob_to_regex(p) for p in _expand_braces(part))

    sections: list[str] = []
    sections.append(f"### 项目路径\n`{project_path}`\n")
    sections.append("### 目录结构")

    # Collect top-level structure with type annotations
    try:
        top_entries = sorted([
            d for d in root.iterdir()
            if d.is_dir() and not d.name.startswith('.')
            and d.name not in ("node_modules", "__pycache__", ".git", "venv", ".venv",
                               "dist", "build", ".tox", ".mypy_cache", ".pytest_cache",
                               "output", "outputs", "results", "logs", ".cache")
        ], key=lambda d: (
            0 if d.name in _VENDOR_DIR_NAMES else
            1 if d.name in _ARCHIVE_DIR_NAMES else
            2 if d.name in submodule_dirs else
            3
        ))
        dir_lines = []
        for d in top_entries:
            if d.name in _VENDOR_DIR_NAMES:
                dir_lines.append(f"- {d.name}/ [vendor — excluded from context]")
            elif d.name in _ARCHIVE_DIR_NAMES:
                dir_lines.append(f"- {d.name}/ [archived — excluded from context]")
            elif d.name in submodule_dirs:
                dir_lines.append(f"- {d.name}/ [submodule — excluded from context]")
            elif d.name in extra_excludes:
                dir_lines.append(f"- {d.name}/ [excluded — excluded from context]")
            else:
                dir_lines.append(f"- {d.name}/")
        sections.append("\n".join(dir_lines))
    except OSError:
        sections.append("(无法读取目录)")

    rel_files, scan = _walk_project_files(root, extra_excludes, submodule_dirs)
    if scan["seconds"] >= 2.0:
        print(
            f"[forge-council] scanned {scan['dirs']} dirs in {scan['seconds']:.1f}s "
            f"({len(rel_files)} files visible)",
            file=sys.stderr, flush=True,
        )

    sections.append("\n### 关键文件内容")
    files_collected = 0
    total_bytes = 0
    seen: set[str] = set()

    def _append(rel: str, label: str, *, explicit: bool = False) -> bool:
        """Read one file into the context if it passes the safety checks."""
        nonlocal total_bytes
        filepath = root / rel
        # Security: verify path is within root and not excluded
        if not _is_safe_within_root(filepath, root):
            return False
        if _should_exclude(filepath, root, submodule_dirs, extra_excludes):
            return False
        if _is_sensitive(filepath, root):
            if explicit:
                print(
                    f"[forge-council] warning: skipped sensitive file requested by "
                    f"--include: {rel}",
                    file=sys.stderr, flush=True,
                )
            return False
        try:
            size = filepath.stat().st_size
            # Read only the cap (+1 to detect truncation) — never load a
            # multi-GB file just to throw away all but the first 8 KB.
            with open(filepath, encoding="utf-8", errors="replace") as handle:
                content = handle.read(_MAX_FILE_BYTES + 1)
            if len(content) > _MAX_FILE_BYTES:
                content = content[:_MAX_FILE_BYTES] + f"\n\n... (截断，共 {size} 字节)"
            sections.append(f"\n---\n**{label}** `{rel}`:\n```\n{content}\n```")
            seen.add(rel)
            total_bytes += len(content)
            return True
        except (OSError, UnicodeDecodeError):
            return False

    # Explicit includes first: they are the caller's stated priorities, so
    # they get the first claim on the byte budget.  They do not consume the
    # 20-file auto-gather budget (the cap exists to bound heuristic picks).
    included_count = 0
    if include_regexes:
        matched = sorted(
            rel for rel in rel_files if any(regex.match(rel) for regex in include_regexes)
        )
        if not matched:
            print(
                f"[forge-council] warning: --include matched no files: "
                f"{', '.join(include_specs)}",
                file=sys.stderr, flush=True,
            )
        else:
            for rel in matched:
                if total_bytes >= _MAX_TOTAL_BYTES:
                    print(
                        f"[forge-council] warning: context byte budget exhausted; "
                        f"skipped remaining --include matches (starting at {rel})",
                        file=sys.stderr, flush=True,
                    )
                    break
                if _append(rel, "显式包含", explicit=True):
                    included_count += 1
            if included_count == 0:
                print(
                    f"[forge-council] warning: --include matched {len(matched)} file(s) "
                    f"but none were included (excluded, sensitive, or unreadable)",
                    file=sys.stderr, flush=True,
                )
        if included_count:
            print(
                f"[forge-council] included {included_count} file(s) via --include",
                file=sys.stderr, flush=True,
            )

    # Collect key files by pattern (brace expansion first — pathlib.glob did
    # not understand `{ts,js}`, so those patterns used to match nothing).
    matchers = [
        ([_glob_to_regex(expanded) for expanded in _expand_braces(pattern)], label, max_files)
        for pattern, label, max_files in _CONTEXT_GATHERERS
    ]

    for regexes, label, max_files in matchers:
        if files_collected >= _MAX_FILES or total_bytes >= _MAX_TOTAL_BYTES:
            break
        matched = sorted(
            rel for rel in rel_files
            if rel not in seen and any(regex.match(rel) for regex in regexes)
        )
        for rel in matched[:max_files]:
            if files_collected >= _MAX_FILES or total_bytes >= _MAX_TOTAL_BYTES:
                break
            if _append(rel, label):
                files_collected += 1

    if files_collected == 0 and included_count == 0:
        return ""

    return "\n".join(sections)


def _read_stdin_utf8() -> str:
    """Read the piped context as UTF-8.

    ``sys.stdin`` decodes with the console encoding — GBK on a Chinese Windows
    box — so a caller that pipes UTF-8 (every caller here does) gets mojibake,
    or a ``UnicodeDecodeError`` on bytes that are not valid GBK.  Read the raw
    bytes instead.  If they are not UTF-8 either, fall back to the stream's own
    encoding and say so, rather than mangling the topic in silence.
    """
    stream = getattr(sys.stdin, "buffer", None)
    if stream is None:  # stdin replaced without a buffer (tests, exotic hosts)
        return sys.stdin.read()
    raw = stream.read()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        fallback = sys.stdin.encoding or "utf-8"
        print(
            f"warning: --context - input is not valid UTF-8; decoding as {fallback}",
            file=sys.stderr,
        )
        return raw.decode(fallback, errors="replace")


def _build_context(
    context_text: str | None,
    project_path: str | None,
    exclude_dirs: Sequence[str],
    include_patterns: Sequence[str] = (),
) -> tuple[str | None, int]:
    """Resolve the discussion context: the stdin sentinel first, then the
    auto-collected project context.  Returns (context, chars collected).

    The order is the point.  ``--context -`` means "read the context from
    stdin", but the sentinel used to be checked *after* the collected project
    context was appended onto it, so the literal "-" became "-<project context>",
    the equality check missed, and the piped context was dropped with a stray
    "-" left at the head of the topic (2026-10-04, a ``--context - --project .``
    review).  Resolve it before anything concatenates onto it.

    ``include_patterns`` are forwarded to the collector; they are explicit
    priority picks on top of the heuristic gatherers (see
    ``_collect_project_context``).
    """
    if context_text == "-":
        context_text = _read_stdin_utf8()

    if include_patterns and not project_path:
        print(
            "[forge-council] warning: --include has no effect without --project",
            file=sys.stderr, flush=True,
        )

    collected = 0
    if project_path:
        extra_excludes: set[str] = set()
        for ex_str in exclude_dirs:
            for part in ex_str.split(","):
                part = part.strip().strip("/")
                if part:
                    extra_excludes.add(part)
        project_context = _collect_project_context(
            project_path,
            extra_excludes=extra_excludes,
            include_patterns=include_patterns,
        )
        collected = len(project_context)
        if project_context:
            context_text = f"{context_text}\n\n{project_context}" if context_text else project_context
    return context_text, collected


def _parse_roles(role_strings: tuple[str, ...]) -> list[AgentRole]:
    """Parse role strings, supporting comma-separated values."""
    roles = []
    for rs in role_strings:
        for r in rs.split(","):
            r = r.strip()
            if not r:
                continue
            try:
                roles.append(AgentRole(r))
            except ValueError:
                available = ", ".join(sorted(role.value for role in AgentRole))
                raise click.BadParameter(
                    f"Unknown role: '{r}'. Available roles: {available}"
                )
    return roles


ProgressCb = Callable[[str, str], None]


# ─── Council type → role roster mapping ────────────────────────────────────────
# Each council type defines a default specialist roster matching the
# corresponding skill definition.  When --type is specified, it overrides
# the default --roles unless the user also passes explicit -r values.

COUNCIL_TYPE_ROSTERS: dict[str, list[AgentRole]] = {
    "debate": [AgentRole.ARCHITECT, AgentRole.UX_DESIGNER, AgentRole.DEVELOPER, AgentRole.RESEARCHER],
    "developer": [AgentRole.DEVELOPER, AgentRole.QA, AgentRole.REVIEWER],
    "product": [AgentRole.PRODUCT, AgentRole.UX_DESIGNER, AgentRole.DEVELOPER, AgentRole.ANALYST],
    "hiring": [AgentRole.TALENT, AgentRole.HIRING_MGR, AgentRole.COMPENSATION, AgentRole.EXECUTIVE, AgentRole.CZECH_LAW, AgentRole.INDUSTRY, AgentRole.REVIEWER],
    "knowledge": [AgentRole.DOCUMENTER, AgentRole.ARCHITECT, AgentRole.RESEARCHER],
    "research": [AgentRole.RESEARCHER, AgentRole.INDUSTRY, AgentRole.ANALYST, AgentRole.REVIEWER],
}


def _run_discuss_with_progress(
    engine: CouncilEngine,
    session: DiscussionSession,
    rounds: int,
    on_progress: ProgressCb | None = None,
) -> tuple[DiscussionSession, bool]:
    """Run discuss() in a sync context with progress callbacks.

    Uses the public ``engine.discuss()`` API so that L1 experience
    recording, calibration, and all engine-level logic are preserved.
    """
    success = False

    try:
        result = asyncio.run(engine.discuss(session, rounds, on_progress=on_progress))
        success = True
        return result, success
    except Exception as e:
        if on_progress:
            on_progress("error", str(e))
        return session, False


# ─── Progress display ─────────────────────────────────────────────────────────

class ProgressDisplay:
    """Rich-based live progress display for discussions."""

    def __init__(self, topic: str, roles: list[AgentRole], rounds: int):
        self.topic = topic
        self.roles = roles
        self.total_rounds = rounds
        self._phase = "starting"
        self._detail = ""
        self.session_rounds = 0

    def _render(self) -> Panel:
        member_names = ", ".join(r.value for r in self.roles)
        if self._phase == "member_call":
            grid = Table.grid(padding=(0, 1))
            grid.add_row(
                Spinner("dots", style="blue"),
                Text(f"Round {self.session_rounds + 1}/{self.total_rounds}", style="bold yellow"),
            )
            grid.add_row("", Text(f"Querying {self._detail}", style="bold cyan"))
            grid.add_row("", Text(f"Members: {member_names}", style="white"))
        elif self._phase == "synthesizing":
            grid = Table.grid(padding=(0, 1))
            grid.add_row(
                Spinner("dots", style="green"),
                Text("Synthesizing council recommendation...", style="bold green"),
            )
            grid.add_row("", Text(f"Members: {member_names}", style="dim"))
        elif self._phase == "done":
            grid = Table.grid()
            grid.add_row(Text(""))
        else:
            grid = Table.grid(padding=(0, 1))
            grid.add_row(Text(f"Topic: {self.topic}", style="bold cyan"))
            grid.add_row(Text(f"Rounds: {self.total_rounds} | Members: {member_names}"))
        return Panel(grid, title="[bold]ForgeCouncil[/bold]", border_style="blue")

    def __call__(self, phase: str, detail: str) -> None:
        self._phase = phase
        self._detail = detail
        if phase == "round_complete":
            self.session_rounds += 1


class PlainProgress:
    """Non-TTY progress: plain stderr lines instead of a Rich Live spinner.

    A Live spinner renders nothing when stdout is piped, so a long discussion
    looked hung after "Collecting context..." (2026-11-18: four HOS-Ralph runs
    were killed while actually waiting on ~100s model calls).  These lines go
    to stderr so stdout stays a clean result stream, and they make the expected
    wait explicit instead of silent.
    """

    def __init__(self) -> None:
        self._round_started: float | None = None

    def __call__(self, phase: str, detail: str) -> None:
        now = time.monotonic()
        if phase == "round_start":
            self._round_started = now
            print(f"[forge-council] {detail}", file=sys.stderr, flush=True)
        elif phase == "member_call":
            print(
                f"[forge-council]   {detail} (a model call can take ~100s)",
                file=sys.stderr, flush=True,
            )
        elif phase == "round_complete":
            elapsed = f" in {now - self._round_started:.0f}s" if self._round_started else ""
            print(f"[forge-council] {detail}{elapsed}", file=sys.stderr, flush=True)
        elif phase in ("synthesizing", "meta_review", "meta_review_done", "done"):
            print(f"[forge-council] {detail}", file=sys.stderr, flush=True)
        elif phase == "error":
            print(f"[forge-council] error: {detail}", file=sys.stderr, flush=True)


def _print_header(topic: str, members: Sequence[str], rounds: int, tier: str):
    member_count = len(members)
    console.print()
    console.print(Panel(
        f"[bold]Topic:[/bold] {topic}\n"
        f"[bold cyan]Experts:[/bold cyan] {member_count} — {', '.join(members)}\n"
        f"[bold]Rounds:[/bold] {rounds}  [bold]Tier:[/bold] {tier}",
        title=f"[bold]ForgeCouncil[/bold]  [dim]{member_count} experts, {rounds} rounds[/dim]",
        border_style="blue",
    ))
    console.print()


def _detect_cross_session_signals(session: DiscussionSession, store: DiscussionStore) -> None:
    """Detect blind-spot signals by comparing current meta-review with recent sessions."""
    if session.meta_review is None:
        return

    recent_mrs = store.load_meta_reviews(limit=10)
    if len(recent_mrs) < 2:
        return  # Need at least 2 sessions for cross-session patterns

    # Count how often each dimension was omitted across recent sessions
    omitted_counts: dict[str, int] = {}
    for mr_data in recent_mrs:
        for d in json.loads(mr_data.get("skipped_dimensions", "[]")):
            name = d.get("name", "")
            if name and d.get("status") in ("unknown", "skipped"):
                omitted_counts[name] = omitted_counts.get(name, 0) + 1

    # Flag dimensions omitted in 3+ of the last 10 sessions
    recurring = {name: count for name, count in omitted_counts.items() if count >= 3}
    if recurring:
        console.print("\n[bold yellow]Cross-Session Blind-Spot Signals:[/bold yellow]")
        for name, count in recurring.items():
            console.print(f"  [red]![/red] '{name}' omitted in {count}/10 recent reviews — consider adding a role to cover it")
        first_dim = next(iter(recurring))
        console.print(f"[dim]Use 'forge-council dimension-add {first_dim} --display-name \"...\" --description \"...\"' to register it.[/dim]")


def _print_results(session: DiscussionSession):
    if sys.stdout.encoding and sys.stdout.encoding.upper() not in ("UTF-8", "UTF8"):
        sys.stdout.reconfigure(encoding="utf-8")
    member_count = len(session.members)
    round_count = len(session.rounds)
    console.print(
        f"[bold dim]────────────────────────────────────────────[/bold dim]\n"
        f"[bold]{member_count}[/bold] experts  ·  [bold]{round_count}[/bold] rounds  ·  "
        f"{', '.join(m.role.value for m in session.members)}\n"
        f"[bold dim]────────────────────────────────────────────[/bold dim]\n"
    )
    for i, round_data in enumerate(session.rounds, 1):
        console.print(f"[bold yellow]━━━ Round {i} ━━━[/bold yellow]")
        for member in session.members:
            response = round_data.responses.get(member.id, "")
            error = round_data.errors.get(member.id, "")
            if error:
                console.print(f"\n[bold red][{member.role.value}][/bold red] [dim](error)[/dim]\n[red]{error}[/red]")
            else:
                console.print(f"\n[bold cyan][{member.role.value}][/bold cyan]\n{response[:500]}{'...' if len(response) > 500 else ''}")
        console.print()
    if session.synthesis:
        console.print("[bold green]━━━ Synthesis ━━━[/bold green]")
        console.print()
        console.print(Markdown(session.synthesis))
        console.print()
    else:
        console.print("[bold red]━━━ 无法生成综合结论（无有效响应）━━━[/bold red]")
        console.print()
    if session.meta_review is not None:
        mr = session.meta_review
        console.print("[bold magenta]━━━ Meta-Review ━━━[/bold magenta]")
        console.print()
        # Loud, explicit failure signal: a fallback meta-review must not be
        # mistaken for a clean "suggest manual review" outcome. The
        # META_REVIEW_ERROR prefix is set by engine._meta_review's diagnostic
        # fallback and carries the root cause (parse error / call error) plus
        # a raw-output preview for debugging.
        if mr.raw_response.startswith("META_REVIEW_ERROR:"):
            reason = mr.raw_response.split("\n", 1)[0].removeprefix("META_REVIEW_ERROR:")
            console.print(f"[bold red]元评审失败（非阻塞）[/bold red] [dim]root cause: {reason}[/dim]")
            if mr.raw_response.count("\n") >= 2:
                preview = mr.raw_response.split("\n--- raw output ---\n", 1)[-1]
                console.print(f"[dim]raw output preview: {preview[:200]}[/dim]")
            console.print("[dim]This is an advisory self-check — the discussion result above is unaffected. "
                          "Check FORGE_COUNCIL_DEBUG logs or `forge-council history` for diagnosis.[/dim]")
            console.print()
        if mr.covered_dimensions:
            console.print("[cyan]Covered dimensions:[/cyan]")
            for d in mr.covered_dimensions:
                display = d.display_name or d.name
                role_str = f" (by {', '.join(d.covered_by)})" if d.covered_by else ""
                console.print(f"  [green]+[/green] {display}{role_str}")
        if mr.skipped_dimensions:
            console.print("[cyan]Skipped / omitted dimensions:[/cyan]")
            for d in mr.skipped_dimensions:
                display = d.display_name or d.name
                if d.status == "skipped":
                    console.print(f"  [yellow]⏭️[/yellow] {display} (skipped)")
                else:
                    console.print(f"  [red]?[/red] {display} (possibly omitted)")
        if mr.unintentional_gaps:
            console.print("[cyan]Unintentional gaps:[/cyan]")
            for gap in mr.unintentional_gaps:
                console.print(f"  [red]![/red] {gap}")
        if mr.blind_spot_signals:
            console.print("[cyan]Blind-spot signals:[/cyan]")
            for s in mr.blind_spot_signals:
                severity_color = {"high": "red", "medium": "yellow", "low": "dim"}.get(s.severity, "white")
                console.print(f"  [{severity_color}]![/{severity_color}] {s.signal_type}: {s.description}")
        if mr.gut_feelings:
            console.print("[cyan]Gut feelings:[/cyan]")
            for gf in mr.gut_feelings:
                console.print(f"  [dim]🤔[/dim] {gf}")
        if mr.next_review_suggestions:
            console.print("[cyan]Next review suggestions:[/cyan]")
            for s in mr.next_review_suggestions:
                console.print(f"  [dim]→[/dim] {s}")
        console.print()


def _print_error_guidance(error: Exception, project_path: str | None, data_dir: str | None):
    """Print actionable guidance when a discussion crashes with an exception.

    The goal is to help the user fix the problem in the calling project
    (e.g., clean up zombie directories) or adjust ForgeCouncil usage,
    rather than debugging within ForgeCouncil itself.
    """
    console.print()
    console.print(Panel(
        "[bold]Discussion failed — suggested actions:[/bold]\n\n"
        + _build_error_guidance(error, project_path),
        title="[bold red]ForgeCouncil Error[/bold red]",
        border_style="red",
    ))
    console.print(f"[dim]To debug, run: forge-council discuss \"test\" --quiet[/dim]")
    console.print(f"[dim]Project data: {resolve_data_dir(data_dir)}[/dim]")


def _build_error_guidance(error: Exception, project_path: str | None) -> str:
    """Build context-specific error guidance based on the exception type."""
    error_str = str(error).lower()
    lines: list[str] = []

    # Timeout / connection errors → likely context too large or proxy down
    if "timeout" in error_str or "timed out" in error_str:
        if project_path:
            lines.append("1. [cyan]Context may be too large.[/cyan] The --project flag collected too many files.")
            lines.append("   → Use --exclude to filter out vendor/archive directories")
            lines.append("   → Or use --context to manually inject only relevant files")
        else:
            lines.append("1. [cyan]API proxy may be down.[/cyan] Check cc-switch at http://127.0.0.1:15721")

    # API / auth errors → proxy or key issue
    elif "auth" in error_str or "api_key" in error_str or "401" in error_str or "403" in error_str:
        lines.append("1. [cyan]API authentication failed.[/cyan] Check your cc-switch proxy configuration")

    # Rate limit
    elif "rate" in error_str or "429" in error_str:
        lines.append("1. [cyan]Rate limited.[/cyan] Reduce --rounds or use a lower --tier (e.g., haiku/fable)")

    # Generic
    else:
        lines.append("1. [cyan]Check API proxy.[/cyan] Verify cc-switch is running at http://127.0.0.1:15721")

    # Always suggest --exclude if --project was used
    if project_path:
        lines.append("")
        lines.append("2. [cyan]Optimize project context:[/cyan]")
        lines.append("   → Use --exclude to filter out vendor/archive directories")
        lines.append("   → Example: --exclude FinRL,vendor,qlib")

    return "\n".join(lines)


def _print_failure_guidance(session: DiscussionSession, project_path: str | None, data_dir: str | None):
    """Print actionable guidance when a discussion completes but fails to synthesize.

    This covers partial failures (some members errored) and total failures
    (all members errored, no synthesis). The guidance helps the user
    adjust their approach rather than retrying the same failing call.
    """
    # Count errors
    total_errors = sum(len(r.errors) for r in session.rounds)
    total_responses = sum(len(r.responses) for r in session.rounds)
    topic_len = len(session.topic)

    lines: list[str] = []

    # Diagnose: context too large
    if topic_len > 10000:
        lines.append(f"• [yellow]Topic is {topic_len:,} chars[/yellow] — likely too much context for experts")
        if project_path:
            lines.append("  → Use --exclude to filter out vendor/archive/third-party directories")
            lines.append("  → Or use --context instead of --project to inject only relevant files")

    # Diagnose: all members failed (API issue).  Also fires when the engine
    # aborted before any round was appended — rounds empty, completion="failed"
    # — which the total_responses==0 alone would have missed (silent failure).
    if total_responses == 0 and (total_errors > 0 or session.completion == "failed"):
        lines.append("• [yellow]All experts failed[/yellow] — likely an API connectivity issue")
        lines.append("  → Verify cc-switch proxy is running at http://127.0.0.1:15721")
        lines.append("  → If it is up, check the *selected provider*: some gateways reject this "
                     "client (HTTP 400) and need an extra request header — see proxy_headers in "
                     "docs/model-call-conventions.md")
        lines.append("  → Try: forge-council discuss \"test\" -r SystemArchitect -n 1 --quiet")

    # Diagnose: partial failures
    elif total_errors > 0:
        failed_roles = set()
        for rnd in session.rounds:
            for member_id, err in rnd.errors.items():
                member = next((m for m in session.members if m.id == member_id), None)
                if member:
                    failed_roles.add(member.role.value)
        lines.append(f"• [yellow]Some experts failed: {', '.join(sorted(failed_roles))}[/yellow]")

    if lines:
        console.print()
        console.print(Panel(
            "[bold]Discussion had issues — suggested actions:[/bold]\n\n" + "\n".join(lines),
            title="[bold yellow]Guidance[/bold yellow]",
            border_style="yellow",
        ))


def _save_report(session: DiscussionSession, path: Path):
    """Save discussion as a markdown report."""
    member_count = len(session.members)
    round_count = len(session.rounds)
    lines = [
        f"# ForgeCouncil Discussion Report", "",
        f"**Topic:** {session.topic}", f"**Date:** {session.created_at.isoformat()}",
        f"**Mode:** {session.mode}", "",
        f"> **{member_count} experts · {round_count} rounds** — {', '.join(m.role.value for m in session.members)}",
        "", "---", "",
    ]
    for i, round_data in enumerate(session.rounds, 1):
        lines.append(f"## Round {i}")
        lines.append("")
        for member in session.members:
            response = round_data.responses.get(member.id, "")
            lines.append(f"### [{member.role.value}]")
            lines.append("")
            lines.append(response)
            lines.append("")
    lines.append("## Synthesis")
    lines.append("")
    lines.append(session.synthesis or "")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    console.print(f"[green]Report saved to {path}[/green]")


def _write_json_text(text: str) -> None:
    """Write already-serialized JSON without Rich line-wrapping.

    ``console.print`` soft-wraps long lines, which inserts real newlines inside
    JSON strings and makes the output unparseable (2026-10-25: ``audit --json``
    failed to parse because a topic string was wrapped).
    """
    sys.stdout.write(text.rstrip("\n") + "\n")


def _print_json(session: DiscussionSession, project: str | None = None):
    member_count = len(session.members)
    round_count = len(session.rounds)
    data: dict[str, Any] = {
        "summary": {"experts": member_count, "rounds": round_count,
                     "roles": [m.role.value for m in session.members],
                     "description": f"{member_count} experts, {round_count} rounds"},
        "id": session.id, "topic": session.topic, "mode": session.mode,
        "project": project or detect_project_name(),
        "members": [{"id": m.id, "role": m.role.value, "model": m.model.model_id, "perspective": m.perspective}
                    for m in session.members],
        "rounds": [{"round": r.round_number, "responses": r.responses, "errors": r.errors}
                    for r in session.rounds],
        "success": bool(session.synthesis),
        # Degradation is part of the result: a scheduler that only reads
        # "success" would treat a partial discussion as a clean one.
        "completion": session.completion,
        "partial_reasons": session.partial_reasons,
        "synthesis": session.synthesis,
        "meta_review": session.meta_review.model_dump() if session.meta_review else None,
        "created_at": session.created_at.isoformat(),
    }
    sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


# ─── CLI ──────────────────────────────────────────────────────────────────────

@click.group()
@click.version_option()
@click.pass_context
def cli(ctx: click.Context):
    """ForgeCouncil — Multi-model council for technical decisions."""
    ctx.ensure_object(dict)


@cli.command(name="discuss")
@click.argument("topic", required=True)
@click.option("--roles", "-r", multiple=True, default=None,
              help="Council member roles, comma-separated. Defaults to the "
                   "configured roster (config --roles/--add) or the built-in trio.")
@click.option("--rounds", "-n", default=None, type=int, help="Number of discussion rounds (default from config).")
@click.option("--tier", "-t", type=click.Choice(["haiku", "fable", "sonnet", "opus", "fast", "strong"]), default=None,
              help="Model tier: haiku/fable/sonnet/opus (CC Switch models). Legacy: fast=sonnet, strong=opus. Default: smart allocation (role tier defaults + round escalation).")
@click.option("--output", "-o", type=click.Path(), help="Save discussion to markdown file.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
@click.option("--quiet", "-q", is_flag=True, help="Minimal output.")
@click.option("--context", "context_text", default=None, help="Additional context (code, project info) to inject into the discussion. Pipe with - to read from stdin.")
@click.option("--project", "project_path", type=click.Path(exists=True), help="Project path to auto-collect code context from. CLI will read key files and inject them as context for experts.")
@click.option("--project-name", "project_name", default=None,
              help="Record this discussion under this project name (store directory and L1 growth tag). "
                   "Use it when running the CLI from outside the project under review; otherwise the name "
                   "is auto-detected from the CWD's git origin. Same effect as FORGE_COUNCIL_PROJECT.")
@click.option("--exclude", "exclude_dirs", multiple=True,
              help="Directories to exclude from --project context (comma-separated). "
                   "Example: --exclude FinRL,vendor. "
                   "ForgeCouncil also auto-excludes vendor/, _archive/, git submodules, "
                   "and nested projects (sub-dirs with own .git or pyproject.toml).")
@click.option("--include", "include_patterns", multiple=True,
              help="Glob(s) to force into --project context before the default gatherers "
                   "(repeatable or comma-separated), e.g. "
                   "--include 'tools/visual-review/review.js'. Included files do not "
                   "consume the 20-file auto-gather budget but still count toward the "
                   "total context byte cap; sensitive/excluded files are skipped.")
@click.option("--triggered-by", hidden=True, help="Internal: who triggered this discussion.")
@click.option("--auto-calibrate", "auto_calibrate", is_flag=True,
              help="Automatically calibrate all experts after the discussion (L2).")
@click.option("--auto-evolve", "auto_evolve", is_flag=True,
              help="After calibration, automatically evolve experts that qualify (L3).")
@click.option("--min-calibrations", default=5, show_default=True,
              help="Minimum calibrated experiences per role for --auto-evolve "
                   "(mirrors `evolve --min-calibrations`).")
@click.option("--min-sessions", default=0, show_default=True,
              help="Auto growth data gate: skip --auto-calibrate/--auto-evolve "
                   "until the growth DB has experiences from at least N distinct "
                   "discussions. A no-op (not an error) below the floor — safe for "
                   "cron-driven discussions that should only feed the growth loop "
                   "once it has accumulated enough data.")
@click.option("--data-dir", "data_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Data directory override. Default: ~/.forge-council/projects/<auto-detected-project-name>/. "
                   "Auto-detection uses git remote or CWD name.")
@click.option("--type", "council_type", type=click.Choice([
    "debate", "developer", "product", "hiring", "knowledge", "research",
]), default=None,
              help="Council type: selects a specialist roster and synthesis format for the domain. "
                   "debate=architecture/strategy, developer=code/architecture review, "
                   "product=requirements/features, hiring=job postings/compensation, "
                   "knowledge=notes/vault/lifecycle, research=evidence/deep investigation.")
@click.option("--mode", "session_mode", type=click.Choice(["standard", "checkpoint", "autonomous", "interactive", "quick"]),
              default=None,
              help="Discussion mode. standard=run all rounds, checkpoint=pause after R1 (emits marker), "
                   "autonomous=all rounds no pause, interactive=pause every round, quick=R1 only+synthesis. "
                   "Default: standard.")
@click.option("--persist-only", "persist_only", is_flag=True,
              help="Skip the actual discussion (already done via agents) and only persist results. "
                   "Requires --synthesis. Used by skill layer to bridge Agent-path results into the growth system.")
@click.option("--synthesis", "synthesis_text", default=None,
              help="Pre-computed synthesis text to persist (used with --persist-only).")
@click.option("--member-responses", "member_responses_json", default=None,
              help="JSON map of {role: response} for persist-only mode. Enables L1 experience "
                   "recording from the skill/agent path. Example: '{\"SystemArchitect\": \"...\"}'.")
@click.option("--meta-review/--no-meta-review", default=True,
              help="Run meta-review self-check after synthesis (default: enabled).")
@click.option("--meta-review-json", default=None,
              help="JSON meta-review data to persist (used with --persist-only).")
@click.option("--no-health-check", "no_health_check", is_flag=True,
              help="Skip the fail-fast proxy health probe before the discussion "
                   "(useful when the proxy is known to be briefly flaky).")
@click.option("--discussion-timeout", "discussion_timeout", type=int, default=None,
              help="Architectural wall-clock budget for the whole discussion (seconds). "
                   "On expiry the discussion stops cleanly, synthesizes from the rounds "
                   "that completed, and is marked PARTIAL instead of being killed externally.")
@click.option("--model-timeout", "model_timeout", type=int, default=None,
              help="Per-model-call timeout in seconds (default: config timeout_seconds, 180). "
                   "Raise it when the upstream provider is slower than ~120s per call.")
@click.option("--max-words", "max_words", type=int, default=None,
              help="Protocol-level output budget: instruct every expert to keep their "
                   "response within N words. Bounds review scope architecturally.")
def discuss(topic: str, roles: tuple[str, ...], rounds: int | None, tier: str | None,
            output: str | None, as_json: bool, quiet: bool, context_text: str | None,
            project_path: str | None, project_name: str | None,
            exclude_dirs: tuple[str, ...], include_patterns: tuple[str, ...],
            triggered_by: str | None, auto_calibrate: bool, auto_evolve: bool,
            min_calibrations: int, min_sessions: int,
            data_dir: str | None, council_type: str | None, session_mode: str | None,
            persist_only: bool, synthesis_text: str | None, member_responses_json: str | None,
            meta_review: bool, meta_review_json: str | None, no_health_check: bool,
            discussion_timeout: int | None, max_words: int | None,
            model_timeout: int | None):
    """Run a council discussion on TOPIC."""
    if len(topic) > 2000:
        console.print("[red]Topic too long (max 2000 characters).[/red]")
        sys.exit(1)
    if not topic.strip():
        console.print("[red]Topic cannot be empty.[/red]")
        sys.exit(1)

    # Identity override must land before ANY resolve_data_dir()/_make_engine()
    # call so the store directory, report path and L1 growth tag all agree.
    if project_name:
        os.environ["FORGE_COUNCIL_PROJECT"] = project_name

    # ── Persist-only mode: bridge from skill layer ──────────────────────────
    # When the skill layer has already run the discussion via agents (Agent
    # path), it uses --persist-only + --synthesis to write the results into
    # the persistence layer so that L1/L2/L3 can function.  Without this
    # bridge, skill-path discussions are invisible to the growth system.
    if persist_only:
        if not synthesis_text:
            console.print("[red]--persist-only requires --synthesis text.[/red]")
            sys.exit(1)
        if not quiet:
            console.print("[dim]Persist-only mode: saving pre-computed results...[/dim]")

        engine, memory = _make_engine(data_dir)
        if not roles:
            roles = tuple(get_default_roles())
        raw_role_strs = list(roles)
        auto_roster = any(r.lower() == "auto" for r in raw_role_strs)
        using_default_roles = tuple(raw_role_strs) == tuple(get_default_roles())

        if council_type and using_default_roles:
            parsed_roles = COUNCIL_TYPE_ROSTERS.get(council_type, _parse_roles(raw_role_strs))
        elif auto_roster:
            parsed_roles, _, _ = auto_select_roster(topic)
        else:
            parsed_roles = _parse_roles(raw_role_strs)

        effective_mode = session_mode or "standard"
        session = engine.build_session(topic, parsed_roles, default_tier=ModelTier(tier) if tier else None, auto_roster=auto_roster)
        session.mode = effective_mode
        session.synthesis = synthesis_text

        # Persist to store + memory (L1 experience recording)
        save_error: Exception | None = None
        try:
            # If member responses were provided, synthesize a fake round so
            # _record_experiences() has data to work with.  Without this,
            # persist-only sessions have rounds=[] and L1 is never recorded.
            if member_responses_json:
                try:
                    member_responses = json.loads(member_responses_json)
                except (json.JSONDecodeError, TypeError):
                    member_responses = {}
                if isinstance(member_responses, dict) and member_responses:
                    from forge_council.models import DiscussionRound
                    fake_responses: dict[str, str] = {}
                    fake_errors: dict[str, str] = {}
                    for member in session.members:
                        resp = member_responses.get(member.role.value, "")
                        fake_responses[member.id] = resp
                    fake_round = DiscussionRound(
                        round_number=1,
                        responses=fake_responses,
                        errors=fake_errors,
                    )
                    session.rounds.append(fake_round)

            # If meta-review JSON was provided, parse and attach
            if meta_review_json:
                try:
                    from forge_council.models import MetaReview
                    session.meta_review = MetaReview.model_validate_json(meta_review_json)
                except Exception:
                    pass  # Non-critical

            _get_store(data_dir).save(session)
        except Exception as e:
            # Persistence is the whole point of persist-only: report it as a
            # hard failure (never a green "persisted" marker), and skip L1 —
            # recording experiences for a session the store can't find would
            # feed the growth loop a session `calibrate --session-id` can never
            # retrieve, silently breaking L2/L3.
            save_error = e
            console.print(f"[red]Failed to save session: {e}[/red]")

        if save_error is not None:
            console.print("[red]Session was not persisted — L1/L2/L3 are skipped for it.[/red]")
            console.print("[dim]Check the store path is writable, then retry the persist.[/dim]")
            print(f"FORGE_COUNCIL_DONE=failed persist_save_error", file=sys.stderr, flush=True)
            sys.exit(1)

        # Record experiences for each role (L1) — works because we added
        # a fake round above when member-responses are available.
        if memory is not None:
            engine._record_experiences(session)

        if not as_json:
            console.print(f"[green]Persisted discussion: {session.id[:8]}[/green]")
            console.print(f"[dim]  Project: {resolve_data_dir(data_dir).name}[/dim]")
            console.print(f"[dim]  Roles: {', '.join(m.role.value for m in session.members)}[/dim]")
            console.print(f"[dim]  Synthesis: {synthesis_text[:100]}{'...' if len(synthesis_text) > 100 else ''}[/dim]")
        else:
            _write_json_text(json.dumps({
                "id": session.id,
                "topic": session.topic,
                "mode": session.mode,
                "project": resolve_data_dir(data_dir).name,
                "roles": [m.role.value for m in session.members],
                "synthesis_length": len(synthesis_text),
                "persisted": True,
            }, indent=2, ensure_ascii=False))

        print(f"FORGE_COUNCIL_DONE=persisted", file=sys.stderr, flush=True)
        return

    # Step 0: Resolve context — the stdin sentinel first, then any auto-collected
    # project context (see _build_context for why the order matters).
    if not quiet and not as_json:
        # Make attribution visible.  A caller that `cd`s into the ForgeCouncil
        # repo just to reach the command silently records the discussion under
        # forge-council (2026-10-24 cc-connect review); showing the resolved
        # project and warning on a reviewed-project mismatch makes that
        # recoverable at call time instead of at audit time.
        resolved = resolve_data_dir(data_dir)
        console.print(f"[dim]Project: {resolved.name} · data: {resolved}[/dim]")
        explicit_identity = bool(project_name) or bool(os.environ.get("FORGE_COUNCIL_PROJECT", "").strip())
        if project_path and data_dir is None and not explicit_identity:
            reviewed = detect_project_name_at(project_path)
            if reviewed and reviewed != resolved.name:
                console.print(
                    f"[yellow]Note: context is from project '{reviewed}' but this discussion "
                    f"will be recorded under '{resolved.name}' (CWD). Pass "
                    f"--project-name {reviewed} to attribute it to the reviewed project.[/yellow]"
                )

    if project_path and not quiet:
        console.print(f"[dim]Collecting context from {project_path}...[/dim]")
    context_text, collected_chars = _build_context(
        context_text, project_path, exclude_dirs, include_patterns
    )
    if collected_chars and not quiet:
        console.print(f"[dim]Context collected: {collected_chars} chars from project files.[/dim]")

    # Step 0b: Inject explicit context into topic if provided
    if context_text:
        context_block = f"\n\n## 上下文（由调用方注入）\n{context_text}\n"
        topic = topic + context_block

    defaults = get_defaults()
    rounds = rounds or defaults.get("default_rounds", 3)
    tier = tier or "fable"

    if triggered_by:
        safe = triggered_by.replace("\n", "").replace("\r", "")[:64]
        print(f"FORGE_COUNCIL_TRIGGER={safe}", file=sys.stderr, flush=True)

    # --roles default: Click's multiple=True yields () when no -r is given, so
    # an empty tuple means "user didn't pass -r".  The effective default roster
    # comes from config.yaml (config --roles/--add) falling back to the trio.
    if not roles:
        roles = tuple(get_default_roles())
    raw_role_strs = list(roles)
    effective_default = tuple(get_default_roles())
    auto_roster = any(r.lower() == "auto" for r in raw_role_strs)
    using_default_roles = tuple(raw_role_strs) == effective_default

    if auto_roster:
        parsed_roles: list[AgentRole] = []
        _, auto_rounds, _ = auto_select_roster(topic)
        rounds = auto_rounds
    elif council_type and using_default_roles:
        # --type overrides default roles when user hasn't specified -r explicitly
        parsed_roles = COUNCIL_TYPE_ROSTERS.get(council_type, _parse_roles(raw_role_strs))
        if not quiet:
            console.print(f"[dim]Council type: {council_type} — using specialist roster: "
                          f"{', '.join(r.value for r in parsed_roles)}[/dim]\n")
    else:
        parsed_roles = _parse_roles(raw_role_strs)
        if len(parsed_roles) > defaults.get("default_max_members", 8):
            console.print("[red]Maximum 8 roles allowed per discussion.[/red]")
            sys.exit(1)

    # Handle --mode: quick mode means 1 round only
    effective_mode = session_mode or "standard"
    if effective_mode == "quick" and rounds > 1:
        rounds = 1
        if not quiet:
            console.print("[dim]Quick mode: reducing to 1 round.[/dim]")

    engine, memory = _make_engine(data_dir)
    if model_timeout:
        engine.timeout = model_timeout
    engine._meta_review_enabled = meta_review
    # Boundedness knobs — architectural constraints so a review is never
    # unbounded and never relies on an external wall-clock kill.  Skill
    # integrations get a default whole-discussion deadline (the mechanism,
    # not the convention: on expiry the discussion degrades to partial and
    # synthesizes from completed rounds instead of being killed).
    if discussion_timeout is None and triggered_by == "skill":
        discussion_timeout = SKILL_DISCUSSION_TIMEOUT
    if discussion_timeout:
        engine.discussion_timeout = discussion_timeout
    if max_words:
        engine.response_budget_words = max_words

    # Fail-fast: probe the proxy before committing to a full discussion.
    # A dead proxy would otherwise burn through members × rounds × retries
    # of timeout before failing.  Disable with --no-health-check.
    if not no_health_check and asyncio.iscoroutinefunction(
        getattr(engine, "check_health", None)
    ):
        if not asyncio.run(engine.check_health()):
            reason = getattr(engine, "health_failure_reason", None) or "no answer from the probe"
            console.print(f"[red]Proxy health check failed — {reason}[/red]")
            console.print("[yellow]The proxy is cc-switch; two different things can be wrong:[/yellow]")
            console.print("[yellow]  • it is not running → start cc-switch and enable the local proxy[/yellow]")
            console.print("[yellow]  • it is running but the selected provider rejects this client → "
                          "some gateways need an extra request header (see proxy_headers in "
                          "docs/model-call-conventions.md)[/yellow]")
            console.print("[yellow]Use --no-health-check to skip this probe if the proxy is only "
                          "briefly flaky.[/yellow]")
            sys.exit(1)

    session = engine.build_session(topic, parsed_roles, default_tier=ModelTier(tier) if tier else None, auto_roster=auto_roster)
    session.mode = effective_mode
    # effective_roles is always list[AgentRole] — when parsed_roles is empty
    # (e.g. auto_roster mode), extract roles from the session members that
    # build_session already created via auto_select_roster.
    effective_roles: list[AgentRole] = (
        parsed_roles
        if parsed_roles
        else [m.role for m in session.members]
    )

    if auto_roster and not as_json:
        _, _, rationale = auto_select_roster(topic)
        console.print(f"[dim]Auto-selected experts: {rationale}[/dim]\n")

    if not as_json:
        role_values = [r.value for r in effective_roles]
        _print_header(topic, role_values, rounds, tier)

    use_spinner = not as_json and not quiet and console.is_terminal
    plain_progress = PlainProgress() if (not as_json and not quiet and not use_spinner) else None
    progress = ProgressDisplay(topic, effective_roles, rounds)

    try:
        if use_spinner:
            with Live(get_renderable=progress._render, console=console, refresh_per_second=4, transient=True):
                session, success = _run_discuss_with_progress(engine, session, rounds, on_progress=progress)
        else:
            session, success = _run_discuss_with_progress(engine, session, rounds, on_progress=plain_progress)
    except Exception as e:
        console.print(f"[red]Error during discussion: {e}[/red]")
        _print_error_guidance(e, project_path, data_dir)
        print(f"FORGE_COUNCIL_DONE=failed error={e}", file=sys.stderr, flush=True)
        sys.exit(1)

    status = "success" if success else "failed"
    error_detail = ""
    if not success:
        # All-members-failed detection.  The engine aborts the round with a
        # RuntimeError BEFORE appending it to session.rounds and marks
        # completion="failed", so we detect from that session state — the old
        # len(errors)==len(responses) loop was unreachable (errors and responses
        # are mutually exclusive per member) and rounds is empty on this path.
        if session.completion == "failed":
            error_detail = " all_members_failed"
            for reason in session.partial_reasons:
                console.print(f"[yellow]  ! {reason}[/yellow]")
        # Provide actionable guidance when discussion fails
        _print_failure_guidance(session, project_path, data_dir)
    elif session.completion == "partial":
        # First-class partial: discussion degraded (member errors or budget
        # exhausted) but synthesis ran.  Emit a distinct completion marker so
        # skill/cron integrations can accept or retry explicitly.
        status = "partial"
        for reason in session.partial_reasons:
            console.print(f"[yellow]  ! {reason}[/yellow]")
    print(f"FORGE_COUNCIL_DONE={status}{error_detail}", file=sys.stderr, flush=True)

    # Emit checkpoint markers for interactive modes — skill layer can use
    # these to pause and ask the user for additional context before continuing.
    if effective_mode in ("checkpoint", "interactive") and success:
        print(f"FORGE_COUNCIL_MODE={effective_mode}", file=sys.stderr, flush=True)

    # Persist the completed discussion. A save failure must be loud (never a
    # silent yellow warning): the discussion ran and L1 experiences were already
    # recorded inside the engine, but without the session in the store it is
    # invisible to history and uncalibratable, so L2/L3 can't run for it.
    save_failed = False
    try:
        _get_store(data_dir).save(session)
    except Exception as e:
        save_failed = True
        console.print(f"[red]Failed to save session: {e}[/red]")
        console.print("[red]Session was not persisted — it won't appear in history, "
                      "and L2/L3 are skipped for it.[/red]")
        print(f"FORGE_COUNCIL_SAVE=failed", file=sys.stderr, flush=True)
        try:
            # Remove the orphaned L1 experiences so they don't inflate growth
            # counts or block `calibrate --session-id` (which would say not found).
            memory.delete_session(session.id)
        except Exception:
            pass

    # Cross-session blind-spot signal detection (Layer 2)
    if not save_failed and meta_review and session.meta_review is not None:
        _detect_cross_session_signals(session, _get_store(data_dir))

    if defaults.get("save_reports", True) and not output:
        # Reports go into the data directory's sessions/ subfolder
        report_dir = resolve_data_dir(data_dir) / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        output = str(report_dir / f"{session.created_at.strftime('%Y%m%d')}_{session.id}.md")

    if output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        _save_report(session, Path(output))

    if as_json:
        _print_json(session, project=resolve_data_dir(data_dir).name)
    else:
        _print_results(session)

    # Close-the-loop nudge: L2 only runs when someone asks.  Without a visible
    # count, uncalibrated experiences accumulate silently and L3 has nothing
    # fresh to evolve from (2026-11: 17 backlog, last calibration 11-04).
    if not save_failed and not as_json and not quiet:
        try:
            backlog = len(memory.load_uncalibrated(limit=100))
        except Exception:
            backlog = 0
        if backlog >= 5:
            console.print(
                f"[dim]{backlog} uncalibrated experience(s) — run "
                f"'forge-council calibrate --all' to close the L2 loop.[/dim]"
            )

    # ── Auto-calibrate (L2) ──────────────────────────────────────────────────
    if not save_failed:
        if auto_calibrate:
            _run_auto_calibrate(data_dir, session.id, as_json, min_sessions=min_sessions)

        if auto_evolve:
            _run_auto_evolve(data_dir, as_json, dry_run=True, min_sessions=min_sessions,
                             min_calibrations=min_calibrations)


def _run_auto_calibrate(data_dir: str | None, session_id: str, as_json: bool = False,
                        min_sessions: int = 0) -> None:
    """Automatically calibrate all uncalibrated experiences from a session."""
    store = _get_store(data_dir)
    memory = RoleMemory()  # Shared cross-project growth DB

    # Growth data gate — same floor as `calibrate --min-sessions`, but a soft
    # no-op here: a cron-triggered discussion shouldn't fail after completing
    # just because the growth DB hasn't accumulated enough data yet.
    accumulated = memory.count_sessions()
    if min_sessions > 0 and accumulated < min_sessions:
        if not as_json:
            console.print(
                f"[dim]Auto-calibrate waiting: {accumulated}/{min_sessions} "
                f"discussions (--min-sessions). No calibration this round.[/dim]"
            )
        return

    uncalibrated = [e for e in memory.load_uncalibrated(limit=50) if e.session_id == session_id]
    if not uncalibrated:
        if not as_json:
            console.print("[dim]No uncalibrated experiences — nothing to calibrate.[/dim]")
        return

    if not as_json:
        console.print(f"\n[cyan]Auto-calibrating {len(uncalibrated)} experiences...[/cyan]")

    try:
        result = asyncio.run(calibrate_session(session_id, store=store, memory=memory))
    except Exception as e:
        if as_json:
            _write_json_text(json.dumps({"error": str(e), "calibrations": [],
                                      "status": "failed"}, ensure_ascii=False))
        else:
            console.print(f"[yellow]Auto-calibration failed: {e}[/yellow]")
        # Explicit failure signal — a cron caller must not mistake this for a
        # clean "nothing to calibrate" no-op.
        print("FORGE_COUNCIL_AUTO=failed 1", file=sys.stderr, flush=True)
        return

    if as_json:
        _write_json_text(json.dumps(result, indent=2, ensure_ascii=False))
        return

    calibrated = [c for c in result.get("calibrations", []) if "outcome" in c and "error" not in c]
    failed = [c for c in result.get("calibrations", []) if "error" in c]

    if calibrated:
        table = Table(title="Auto-Calibration Results")
        table.add_column("Role", style="cyan")
        table.add_column("Outcome", style="green")
        table.add_column("Notes", style="dim")
        for c in calibrated:
            table.add_row(c["role"], c["outcome"], c.get("notes", "")[:60])
        console.print(table)

    if failed:
        console.print(f"\n[yellow]{len(failed)} calibrations failed:[/yellow]")
        for c in failed:
            console.print(f"  [red]![/red] {c['role']}: {c['error'][:80]}")
        print(f"FORGE_COUNCIL_AUTO=failed {len(failed)}", file=sys.stderr, flush=True)

    console.print(f"\n[green]Calibrated {len(calibrated)}/{len(result.get('calibrations', []))} experiences.[/green]")


def _run_auto_evolve(data_dir: str | None, as_json: bool, dry_run: bool = True,
                     min_sessions: int = 0, min_calibrations: int = 5,
                     scope: str = "global") -> None:
    """Check all roles for evolution eligibility and evolve those that qualify.

    dry_run=True (default): only reports suggestions, does not write to roles.py.
    dry_run=False: applies suggestions to roles.py. Requires explicit opt-in.
    """
    store = _get_store(data_dir)
    memory = RoleMemory()  # Use shared cross-project growth DB
    engine = _make_engine(data_dir)[0]

    # Growth data gate — same floor as `evolve --min-sessions`, soft no-op:
    # per-role calibration count alone isn't enough (5 calibrations across 1-2
    # sessions still fits noise), but a cron run shouldn't fail below the floor.
    accumulated = memory.count_sessions()
    if min_sessions > 0 and accumulated < min_sessions:
        if not as_json:
            console.print(
                f"[dim]Auto-evolve waiting: {accumulated}/{min_sessions} "
                f"discussions (--min-sessions). No evolution this round.[/dim]"
            )
        return

    if not as_json:
        mode = "[cyan](dry-run)[/cyan]" if dry_run else "[yellow](writing)[/yellow]"
        console.print(f"\n[cyan]Checking which experts qualify for evolution... {mode}[/cyan]")

    # Use calibrated count (by_outcome), not total count (by_role),
    # because evolve_role() requires min_calibrations calibrated experiences.
    calibrated_by_role: dict[str, int] = {}
    for role in AgentRole:
        # Count calibrated experiences for this role across all outcomes
        role_experiences = memory.load_for_role(role, limit=100)
        calibrated_count = sum(1 for e in role_experiences if e.outcome is not None)
        calibrated_by_role[role.value] = calibrated_count

    evolved_any = False
    failures: list[tuple[str, str]] = []          # (role, error) — API/apply errors
    evolved_roles: list[str] = []
    waiting_roles: list[str] = []

    # Evolution analyzes cross-project data, so write to the shared growth
    # overrides by default (all projects pick it up); --scope project targets
    # this project's data dir instead.  Created outside the loop so the
    # post-loop consolidation works even when no role qualifies.
    if scope == "project":
        writer = EvolutionWriter(data_file=resolve_data_dir(data_dir) / "role_overrides.yaml")
    else:
        writer = EvolutionWriter(data_file=resolve_growth_overrides_path())

    for role in AgentRole:
        count = calibrated_by_role.get(role.value, 0)
        if count < min_calibrations:
            if not as_json:
                console.print(f"  [dim]{role.value}: {count}/{min_calibrations} calibrations (waiting)[/dim]")
            waiting_roles.append(role.value)
            continue

        if not as_json:
            console.print(f"  [green]{role.value}: {count} calibrations — evolving[/green]")

        try:
            report = asyncio.run(engine._async_evolve_role(role, memory, min_calibrations=min_calibrations))
        except Exception as e:
            failures.append((role.value, str(e)))
            if not as_json:
                console.print(f"  [yellow]{role.value}: evolution failed — {e}[/yellow]")
            continue

        if report is None:
            # Shouldn't happen since we check count >= min_calibrations above, but handle it
            if not as_json:
                console.print(f"  [dim]{role.value}: not enough calibrated data[/dim]")
            waiting_roles.append(role.value)
            continue

        has_suggestions = bool(report.suggested_perspective_additions or report.suggested_framework_changes)
        if not has_suggestions:
            if not as_json:
                console.print(f"  [dim]{role.value}: no suggestions this round[/dim]")
            continue

        # Apply or preview changes (writer resolved once, before the loop).
        try:
            result = writer.apply(report, dry_run=dry_run)
            applied = result.get("applied", [])
            skipped = result.get("skipped", [])
            if not as_json:
                if dry_run:
                    console.print(f"  [cyan]{role.value}: {len(applied)} suggestions (dry-run — not written)[/cyan]")
                    console.print(f"  [dim]Use 'forge-council evolve --role {role.value} --apply' to apply.[/dim]")
                else:
                    console.print(f"  [green]{role.value}: applied {len(applied)} changes to role overrides[/green]")
                for item in applied:
                    console.print(f"    {'+ ' if dry_run else '✓ '}{item}")
                if skipped:
                    console.print(f"  [dim]{role.value}: {len(skipped)} already present[/dim]")
            evolved_any = True
            evolved_roles.append(role.value)
        except Exception as e:
            failures.append((role.value, str(e)))
            if not as_json:
                console.print(f"  [yellow]{role.value}: apply failed — {e}[/yellow]")

    if not dry_run:
        # Consolidate every role already in the override file, including roles
        # that had no new suggestions this round: the bloat is cumulative.
        for agent_role in AgentRole:
            changes = _consolidate_if_needed(engine, writer, agent_role)
            if changes and not as_json:
                detail = ", ".join(f"{part}={chars}" for part, chars in changes.items())
                console.print(f"  [green]{agent_role.value}: consolidated ({detail})[/green]")

    if as_json:
        # Structured output so programmatic callers can distinguish failures from
        # a legitimate no-op. Never empty output (regression: was silent in --json).
        _write_json_text(json.dumps({
            "evolved": evolved_roles,
            "waiting": waiting_roles,
            "failed": [{"role": r, "error": err} for r, err in failures],
            "min_calibrations": min_calibrations,
            "dry_run": dry_run,
            "status": "ok" if not failures else "failed",
        }, indent=2, ensure_ascii=False))
        return

    if failures:
        console.print(f"\n[yellow]{len(failures)} evolution attempt(s) failed (API/apply errors):[/yellow]")
        for role, err in failures:
            console.print(f"  [red]![/red] {role}: {err[:100]}")
        # Explicit failure signal — a cron caller must not read the absence of a
        # success message as a clean "no roles qualified" no-op.
        print(f"FORGE_COUNCIL_AUTO=failed {len(failures)}", file=sys.stderr, flush=True)

    if evolved_any:
        console.print("\n[green]Evolution complete. Suggestions written to "
                      "<data-dir>/role_overrides.yaml.[/green]")
    elif failures:
        console.print("[yellow]No evolution succeeded — the failures above are errors to retry, "
                      "NOT a 'no roles qualified' state.[/yellow]")
    else:
        console.print("\n[dim]No roles qualified for evolution this round.[/dim]")


def _consolidate_if_needed(engine: "CouncilEngine", writer: EvolutionWriter,
                           role: AgentRole) -> dict[str, int]:
    """Rewrite over-budget perspective/framework, or leave them.

    L3 is append-only so it never silently drops guidance; the cost is that the
    same instruction gets appended in paraphrase form every few runs.  Once a
    part exceeds its budget we ask the strongest model to merge duplicates while
    preserving every distinct instruction.  Returns the parts that changed and
    their new lengths.
    """
    changes: dict[str, int] = {}
    perspective = writer.get_perspective(role)
    if len(perspective) > MAX_PERSPECTIVE_CHARS:
        consolidated = asyncio.run(
            engine._async_consolidate_role(role, perspective, MAX_PERSPECTIVE_CHARS)
        )
        if consolidated and consolidated != perspective:
            writer.set_perspective(role, consolidated)
            changes["perspective"] = len(consolidated)
    prompt = writer.get_prompt(role)
    if len(prompt) > MAX_PROMPT_CHARS:
        consolidated = asyncio.run(
            engine._async_consolidate_prompt(role, prompt, MAX_PROMPT_CHARS)
        )
        if consolidated and consolidated != prompt:
            writer.set_prompt(role, consolidated)
            changes["framework"] = len(consolidated)
    return changes


def _roles_eligible_for_evolution(memory: "RoleMemory", min_calibrations: int = 5) -> dict[str, int]:
    """Count calibrated experiences per role and flag those at/above the L3
    evolution threshold (mirrors _run_auto_evolve's qualification).

    Used after batch calibration so the L2→L3 handoff is visible: the user
    immediately sees which roles can now be evolved.
    """
    eligible: dict[str, int] = {}
    for role in AgentRole:
        experiences = memory.load_for_role(role, limit=100)
        calibrated = sum(1 for e in experiences if e.outcome is not None)
        if calibrated >= min_calibrations:
            eligible[role.value] = calibrated
    return eligible


@cli.command(name="calibrate")
@click.option("--session-id", "-s", required=False, help="Discussion session ID to calibrate.")
@click.option("--all", "calibrate_all", is_flag=True,
              help="Batch-calibrate every uncalibrated experience across all "
                   "projects in the shared growth DB. The outcome (synthesis) is "
                   "loaded from each experience's origin project store. "
                   "Mutually exclusive with --session-id.")
@click.option("--limit", "limit", default=200, show_default=True,
              help="Max uncalibrated experiences to process per --all run.")
@click.option("--min-sessions", default=0, show_default=True,
              help="L2 data gate: refuse to calibrate until the growth DB has "
                   "experiences from at least N distinct discussions. The growth "
                   "loop fits noise to noise below this floor.")
@click.option("--data-dir", "data_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Directory for ForgeCouncil data. Defaults to ~/.forge-council/projects/<project-name>/.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def calibrate(session_id: str | None, calibrate_all: bool, limit: int,
              min_sessions: int, data_dir: str | None, as_json: bool):
    """Calibrate experts' judgments from past discussions (L2).

    Two modes:
      --session-id <id>  calibrate one session's experiences
      --all              batch-calibrate every uncalibrated experience in the
                         shared cross-project growth DB
    """
    from forge_council.calibration import (
        Calibrator, calibrate_session, calibrate_all_uncalibrated,
    )

    if calibrate_all and session_id:
        console.print("[red]--all and --session-id are mutually exclusive.[/red]")
        sys.exit(1)
    if not calibrate_all and not session_id:
        console.print("[red]Specify --session-id <id> or --all.[/red]")
        sys.exit(1)

    memory = RoleMemory()  # Shared cross-project growth DB

    # L2 data gate (review: "无数据门槛，拿噪声拟合噪声") — the growth DB is
    # shared across projects, so the floor counts accumulated discussions globally.
    accumulated = memory.count_sessions()
    if min_sessions > 0 and accumulated < min_sessions:
        console.print(
            f"[red]Insufficient growth data: {accumulated} discussions recorded, "
            f"need at least {min_sessions} to calibrate (--min-sessions).[/red]"
        )
        console.print("[dim]Calibrating from a handful of sessions feeds noise into "
                      "L3 evolution. Record more discussions first, or lower the gate.[/dim]")
        sys.exit(1)

    # ── Batch mode: every uncalibrated experience across all projects ─────────
    if calibrate_all:
        uncalibrated_total = len(memory.load_uncalibrated(limit=limit))
        if uncalibrated_total == 0:
            console.print("[green]No uncalibrated experiences — nothing to calibrate.[/green]")
            return
        console.print(f"[cyan]Batch-calibrating up to {uncalibrated_total} uncalibrated "
                      f"experiences across all projects "
                      f"(growth DB spans {accumulated} discussions)...[/cyan]")

        try:
            result = asyncio.run(calibrate_all_uncalibrated(memory, limit=limit))
        except Exception as e:
            console.print(f"[red]Batch calibration failed: {e}[/red]")
            print("FORGE_COUNCIL_AUTO=failed 1", file=sys.stderr, flush=True)
            sys.exit(1)

        if as_json:
            _write_json_text(json.dumps(result, indent=2, ensure_ascii=False))
            return

        calibrated = [c for c in result.get("calibrations", []) if "outcome" in c and "error" not in c]
        failed = [c for c in result.get("calibrations", []) if "error" in c]

        if calibrated:
            table = Table(title="Batch Calibration Results")
            table.add_column("Role", style="cyan")
            table.add_column("Outcome", style="green")
            table.add_column("Notes", style="dim")
            for c in calibrated:
                table.add_row(c["role"], c["outcome"], c.get("notes", "")[:60])
            console.print(table)

        for skip in result.get("skipped_sessions", []):
            console.print(f"  [yellow]⏭️[/yellow] skipped session {skip['session_id'][:8]}: {skip['reason']}")

        if failed:
            console.print(f"\n[yellow]{len(failed)} calibrations failed:[/yellow]")
            for c in failed:
                console.print(f"  [red]![/red] {c['role']}: {c['error'][:80]}")

        total_cal = len(result.get("calibrations", []))
        console.print(f"\n[green]Calibrated {len(calibrated)}/{total_cal} experiences "
                      f"across {result.get('sessions_processed', 0)} sessions "
                      f"({result.get('sessions_skipped', 0)} skipped).[/green]")

        # L2→L3 handoff: show which roles have crossed the evolution threshold
        # so the growth loop isn't a dead end the user has to rediscover.
        eligible = _roles_eligible_for_evolution(memory, min_calibrations=5)
        if eligible:
            console.print("\n[bold green]Roles ready for evolution (L3):[/bold green]")
            for role_name, count in sorted(eligible.items(), key=lambda kv: -kv[1]):
                console.print(f"  [cyan]{role_name}[/cyan]: {count} calibrations")
            console.print("[dim]Run 'forge-council evolve --all --apply' to evolve these roles.[/dim]")
        else:
            console.print("[dim]No role has reached 5 calibrations yet — keep discussing, "
                          "then re-run 'forge-council calibrate --all'.[/dim]")
        return

    # ── Single-session mode ────────────────────────────────────────────────────
    store = _get_store(data_dir)

    session = store.load(session_id)
    if session is None:
        console.print(f"[red]Session '{session_id}' not found.[/red]")
        sys.exit(1)

    if not session.synthesis:
        console.print("[yellow]Session has no synthesis — calibrate after a completed discussion.[/yellow]")
        sys.exit(1)

    uncalibrated = [e for e in memory.load_uncalibrated(limit=50) if e.session_id == session_id]
    if not uncalibrated:
        console.print(f"[yellow]No uncalibrated experiences found for session '{session_id}'.[/yellow]")
        console.print("[dim]Experiences are only recorded when RoleMemory is enabled.[/dim]")
        sys.exit(0)

    console.print(f"[cyan]Calibrating {len(uncalibrated)} experiences from session "
                  f"{session_id[:8]} (growth DB spans {accumulated} discussions)...[/cyan]")

    try:
        result = asyncio.run(calibrate_session(session_id, store=store, memory=memory))
    except Exception as e:
        console.print(f"[red]Calibration failed: {e}[/red]")
        sys.exit(1)

    if as_json:
        _write_json_text(json.dumps(result, indent=2, ensure_ascii=False))
        return

    if result.get("note"):
        console.print(f"[yellow]{result['note']}[/yellow]")
        return

    calibrated = [c for c in result.get("calibrations", []) if "outcome" in c and "error" not in c]
    failed = [c for c in result.get("calibrations", []) if "error" in c]

    if calibrated:
        table = Table(title="Calibration Results")
        table.add_column("Role", style="cyan")
        table.add_column("Outcome", style="green")
        table.add_column("Notes", style="dim")
        for c in calibrated:
            table.add_row(c["role"], c["outcome"], c.get("notes", "")[:60])
        console.print(table)

    if failed:
        console.print(f"\n[yellow]{len(failed)} calibrations failed:[/yellow]")
        for c in failed:
            console.print(f"  [red]![/red] {c['role']}: {c['error'][:80]}")

    console.print(f"\n[green]Calibrated {len(calibrated)}/{len(result.get('calibrations', []))} experiences.[/green]")


@cli.command(name="outcome")
@click.option("--session-id", "-s", required=True, help="Discussion session ID.")
@click.option("--result", required=True,
              help="What actually happened after the discussion (real-world result). "
                   "L2 calibrates against this instead of the council's own synthesis.")
@click.option("--data-dir", "data_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Directory for ForgeCouncil data. Defaults to "
                   "~/.forge-council/projects/<project-name>/.")
def outcome(session_id: str, result: str, data_dir: str | None):
    """Record the real-world outcome of a past discussion.

    Without this, L2 can only judge an expert against the council's own
    synthesis — a self-referential signal that confirmed 56 and rejected 0 of
    101 experiences (2026-11-04 audit).  Record the actual result here, then run
    ``forge-council calibrate --session-id`` / ``--all``; calibration uses this
    text as ground truth.

    Run from the project the discussion belongs to (or pass --data-dir).
    """
    store = _get_store(data_dir)
    if not store.set_actual_outcome(session_id, result):
        console.print(
            f"[red]Session {session_id} not found in {store.db_path}.[/red]\n"
            "[dim]Run from the project the discussion belongs to, or pass "
            "--data-dir. The session may have been stored under another project.[/dim]"
        )
        sys.exit(1)
    console.print(f"[green]Actual outcome recorded for session {session_id}.[/green]")
    # A session may already have been calibrated against the synthesis by the
    # weekly job.  Without this reset, the real ground truth would never be
    # read: `calibrate` only processes rows whose outcome is NULL.
    reset = RoleMemory().reset_session_calibration(session_id)
    if reset:
        console.print(f"[dim]{reset} experience(s) reset to uncalibrated — the next "
                      f"calibrate will re-judge with the real outcome.[/dim]")
    console.print("[dim]Next: forge-council calibrate --session-id "
                  f"{session_id}  (or --all)[/dim]")


@cli.command(name="evolve")
@click.option("--role", "-r", type=click.Choice([r.value for r in AgentRole]),
              help="Role to analyze and evolve (omit with --all to evolve all qualifying roles).")
@click.option("--all", "evolve_all", is_flag=True,
              help="Evolve all roles with enough calibration data.")
@click.option("--auto", "auto_mode", is_flag=True,
              help="Auto-scan mode (cron-friendly): evolve every role that "
                   "qualifies, with no --role/--all needed. A no-op below the "
                   "--min-sessions floor. Default is dry-run; add --apply to write.")
@click.option("--min-calibrations", default=5, show_default=True,
              help="Minimum calibrated experiences needed.")
@click.option("--min-sessions", default=0, show_default=True,
              help="L3 data gate: refuse to evolve until the growth DB has "
                   "experiences from at least N distinct discussions. Per-role "
                   "--min-calibrations alone still fits noise when only a couple "
                   "of sessions were ever calibrated.")
@click.option("--data-dir", "data_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Directory for ForgeCouncil data. Defaults to ~/.forge-council/projects/<project-name>/.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
@click.option("--apply", "apply_changes", is_flag=True,
              help="Apply suggestions to the role overrides file.")
@click.option("--dry-run", "dry_run", is_flag=True,
              help="Preview changes without writing.")
@click.option("--scope", type=click.Choice(["global", "project"]), default="global",
              show_default=True,
              help="Where to write evolution: 'global' writes to the shared "
                   "~/.forge-council/growth/role_overrides.yaml so every project "
                   "picks it up; 'project' writes to <data-dir>/role_overrides.yaml "
                   "for project-specific tuning.")
def evolve(role: str | None, evolve_all: bool, auto_mode: bool, min_calibrations: int, min_sessions: int,
           data_dir: str | None, as_json: bool, apply_changes: bool, dry_run: bool, scope: str):
    """Analyze experts' calibration history and propose improvements (L3).

    Use --role to target a specific role, --all to evolve every role that has
    enough calibration data, or --auto for a cron-friendly scan that evolves
    whatever qualifies (a no-op until the --min-sessions floor is reached).
    """
    if auto_mode:
        if role or evolve_all:
            console.print("[red]--auto cannot be combined with --role or --all.[/red]")
            sys.exit(1)
        _run_auto_evolve(data_dir, as_json, dry_run=not apply_changes,
                         min_sessions=min_sessions, min_calibrations=min_calibrations,
                         scope=scope)
        return

    if not role and not evolve_all:
        console.print("[red]Specify --role <name>, --all, or --auto.[/red]")
        sys.exit(1)
    if role and evolve_all:
        console.print("[red]--role and --all are mutually exclusive.[/red]")
        sys.exit(1)

    engine, memory = _make_engine(data_dir)
    store = _get_store(data_dir)

    # L3 data gate (review: "无数据门槛，拿噪声拟合噪声") — a session floor on
    # top of the per-role calibration count. Without it, 5 calibrations spread
    # over 1-2 sessions still produce noise-fitted bias patterns.
    accumulated = memory.count_sessions()
    if min_sessions > 0 and accumulated < min_sessions:
        console.print(
            f"[red]Insufficient growth data: {accumulated} discussions recorded, "
            f"need at least {min_sessions} to evolve (--min-sessions).[/red]"
        )
        console.print("[dim]Evolution fits bias patterns from calibrated history; "
                      "a thin dataset just encodes noise. Record more discussions, "
                      "or lower the gate.[/dim]")
        sys.exit(1)

    roles_to_process: list[tuple[AgentRole, str]] = []

    if evolve_all:
        # Qualify by CALIBRATED count, not total count (F3): a role with 8 total
        # experiences but only 2 calibrated has no evolution signal yet.  The old
        # stats()["by_role"] total-count check let it through, _async_evolve_role
        # returned None, and `--all` claimed an analysis ran when none could.
        for r in AgentRole:
            role_experiences = memory.load_for_role(r, limit=100)
            calibrated_count = sum(1 for e in role_experiences if e.outcome is not None)
            if calibrated_count >= min_calibrations:
                roles_to_process.append((r, f"[cyan]Analyzing {r.value}'s calibration history...[/cyan]"))
            else:
                roles_to_process.append((r, None))
    else:
        agent_role = AgentRole(role)  # type: ignore[arg-type]
        roles_to_process.append((agent_role, f"[cyan]Analyzing {agent_role.value}'s calibration history...[/cyan]"))

    reports: dict[AgentRole, EvolutionReport | None] = {}

    for agent_role, status_msg in roles_to_process:
        if status_msg is None:
            continue
        if not as_json:
            console.print(status_msg)
        try:
            report = asyncio.run(engine._async_evolve_role(agent_role, memory, min_calibrations))
        except Exception as e:
            console.print(f"[red]Evolution analysis failed for {agent_role.value}: {e}[/red]")
            reports[agent_role] = None
            continue
        if report is None:
            count = sum(1 for e in memory.load_for_role(agent_role, limit=100)
                        if e.outcome is not None)
            if not as_json:
                console.print(f"[yellow]Insufficient data: {count} calibrated experiences for {agent_role.value}[/yellow]")
            reports[agent_role] = None
        else:
            reports[agent_role] = report

    # Filter to roles that produced reports with suggestions
    actionable = {r: rep for r, rep in reports.items() if rep is not None
                  and (rep.suggested_perspective_additions or rep.suggested_framework_changes)}

    if not actionable and not as_json:
        console.print("[dim]No roles produced actionable suggestions.[/dim]")
        return

    if as_json:
        output = {
            r.value: rep.to_dict() if rep else None
            for r, rep in reports.items()
        }
        _write_json_text(json.dumps(output, indent=2, ensure_ascii=False))
        return

    # Print reports
    for agent_role, report in actionable.items():
        console.print(f"\n[bold]Evolution Report: {agent_role.value}[/bold]")
        console.print(f"Confidence: [cyan]{report.confidence}[/cyan]")
        if report.blinders:
            console.print("\n[bold yellow]Blind Spots:[/bold yellow]")
            for b in report.blinders:
                console.print(f"  - {b}")
        if report.biases:
            console.print("\n[bold yellow]Bias Patterns:[/bold yellow]")
            for b in report.biases:
                console.print(f"  - {b}")
        if report.suggested_perspective_additions:
            console.print("\n[bold green]Perspective Additions:[/bold green]")
            for a in report.suggested_perspective_additions:
                console.print(f"  + {a}")
        if report.suggested_framework_changes:
            console.print("\n[bold green]Framework Changes:[/bold green]")
            for c in report.suggested_framework_changes:
                console.print(f"  → {c}")
        if report.summary:
            console.print(f"\n[dim]{report.summary}[/dim]")

    # Apply / dry-run
    if not (apply_changes or dry_run):
        console.print("\n[green]Analysis complete.[/green]")
        console.print("[dim]Use --apply to write suggestions into the role "
                      "overrides (global growth file by default, --scope project "
                      "for this project).[/dim]")
        return

    # Write into the data dir resolved from --data-dir (F8): the old
    # EvolutionWriter() default targeted the package's roles_data.yaml,
    # ignoring --data-dir entirely. Evolution analyzes cross-project data, so
    # it writes to the shared growth overrides by default; --scope project
    # targets this project's own override file.
    if scope == "project":
        evolution_file = resolve_data_dir(data_dir) / "role_overrides.yaml"
    else:
        evolution_file = resolve_growth_overrides_path()
    writer = EvolutionWriter(data_file=evolution_file)
    all_applied: list[str] = []
    all_skipped: list[str] = []

    for agent_role, report in actionable.items():
        result = writer.apply(report, dry_run=dry_run)
        all_applied.extend(result.get("applied", []))
        all_skipped.extend(result.get("skipped", []))

    consolidated_roles: list[tuple[str, dict[str, int]]] = []
    if not dry_run:
        # Every role in the override file, not just this round's actionable set:
        # an already-bloated perspective needs cleanup even without new advice.
        for agent_role in AgentRole:
            changes = _consolidate_if_needed(engine, writer, agent_role)
            if changes:
                consolidated_roles.append((agent_role.value, changes))

    if dry_run:
        console.print(f"\n[cyan]Dry run — {len(all_applied)} changes would be applied to {evolution_file.name}[/cyan]")
        for item in all_applied:
            console.print(f"  + {item}")
    else:
        console.print(f"\n[green]Applied {len(all_applied)} changes to {evolution_file}[/green]")
        for item in all_applied:
            console.print(f"  ✓ {item}")
        for role_name, changes in consolidated_roles:
            detail = ", ".join(f"{part}={chars}" for part, chars in changes.items())
            console.print(f"  [green]~ {role_name}: consolidated ({detail})[/green]")
        console.print("[dim]Review: 'git diff --no-index /dev/null "
                      f"{evolution_file}' (or read the file).[/dim]")

    if all_skipped:
        console.print(f"\n[dim]{len(all_skipped)} items already present (skipped)[/dim]")


@cli.command()
@click.option("--roles", "-r", multiple=True,
              help="Replace the default discuss roster with these roles "
                   "(comma-separated, e.g. --roles SystemArchitect,SecurityArchitect).")
@click.option("--add", "add_role", type=click.Choice([r.value for r in AgentRole]),
              help="Append a role to the default discuss roster.")
@click.option("--model", "model_specs", multiple=True,
              help="Set the model ID for a tier: --model haiku=claude-haiku-4-5 "
                   "(repeatable; tier is one of: haiku, fable, sonnet, opus). "
                   "Set to 'auto' (--model fable=auto) to let cc-switch map the bare tier name.")
@click.option("--alias-mode", "alias_mode",
              type=click.Choice(["tier", "full_id"]),
              help="Model naming mode: 'tier' sends bare tier names (haiku/fable/sonnet/opus) "
                   "so cc-switch maps them per your subscription; 'full_id' sends full Claude "
                   "model IDs. Auto-detected: 'tier' when proxy is cc-switch (127.0.0.1:15721).")
def config(roles: tuple[str, ...], add_role: str | None,
           model_specs: tuple[str, ...], alias_mode: str | None):
    """Manage council configuration (default roster and model mapping).

    The default roster is used by `discuss` when no -r is given.  Model
    mapping controls which model ID each tier (haiku/fable/sonnet/opus) sends
    to the proxy.  Changes persist to config.yaml (gitignored, per-user).
    Run without options to view the current configuration.
    """
    from forge_council.config import (
        load_config, save_config, get_tier_models, use_tier_aliases, get_proxy_url,
    )
    from forge_council.engine import CouncilEngine

    valid_tiers = {"haiku", "fable", "sonnet", "opus"}

    # ── Model mapping (--model / --alias-mode) ─────────────────────────────
    if model_specs or alias_mode:
        data = load_config()
        if alias_mode:
            data["model_alias_mode"] = alias_mode
            console.print(f"[green]Model alias mode set: {alias_mode}[/green]")
            if alias_mode == "tier":
                console.print("[dim]ForgeCouncil will send bare tier names "
                              "(haiku/fable/sonnet/opus); cc-switch maps them "
                              "per your subscription.[/dim]")
            else:
                console.print("[dim]ForgeCouncil will send full Claude model IDs "
                              "(e.g. claude-sonnet-4-6).[/dim]")
        for spec in model_specs:
            if "=" not in spec:
                console.print(f"[red]--model expects <tier>=<id>, got '{spec}'. "
                              f"Example: --model haiku=claude-haiku-4-5[/red]")
                sys.exit(1)
            tier_name, model_id = spec.split("=", 1)
            tier_name = tier_name.strip()
            model_id = model_id.strip()
            if tier_name not in valid_tiers:
                console.print(f"[red]Unknown tier '{tier_name}'. Valid tiers: "
                              f"{', '.join(sorted(valid_tiers))}[/red]")
                sys.exit(1)
            providers = data.setdefault("providers", {}).setdefault("claude", {})
            models = providers.setdefault("models", {})
            models[tier_name] = model_id
            console.print(f"[green]Model for {tier_name} set: {model_id}[/green]")
        save_config(data)
        console.print("[dim]Changes written to config.yaml. "
                      "Run 'forge-council config' to view.[/dim]")
        return

    if roles or add_role:
        data = load_config()
        new_roles = list(roles) if roles else list(get_default_roles(data))
        if roles:
            # Accept comma-separated + repeated -r, validated against AgentRole.
            valid_values = {r.value for r in AgentRole}
            new_roles = []
            for chunk in roles:
                for name in (c.strip() for c in chunk.split(",")):
                    if not name:
                        continue
                    if name not in valid_values:
                        console.print(f"[red]Unknown role '{name}'. Valid roles: "
                                      f"{', '.join(sorted(valid_values))}[/red]")
                        sys.exit(1)
                    new_roles.append(name)
            if not new_roles:
                console.print("[red]--roles requires at least one role.[/red]")
                sys.exit(1)
        if add_role:
            if add_role in new_roles:
                console.print(f"[yellow]Role '{add_role}' is already in the default roster.[/yellow]")
            else:
                new_roles.append(add_role)
        data["default_roles"] = new_roles
        save_config(data)
        console.print(f"[green]Default roster set: {', '.join(new_roles)}[/green]")
        console.print("[dim]Applied to 'discuss' when no -r is given. "
                      "Run 'forge-council config' to view.[/dim]")
        return

    # ── View current configuration ─────────────────────────────────────────
    table = Table(title="Available Council Roles")
    table.add_column("Role", style="cyan")
    table.add_column("Perspective", style="dim")
    for role in AgentRole:
        perspective = CouncilEngine.ROLE_PERSPECTIVES.get(role, "")
        table.add_row(role.value, perspective[:80] + "..." if len(perspective) > 80 else perspective)
    console.print(table)
    current = get_default_roles()
    console.print(f"\n[cyan]Current default roster:[/cyan] {', '.join(current)}")

    # Model mapping display
    tier_models = get_tier_models()
    alias = use_tier_aliases()
    proxy = get_proxy_url()
    mode_label = "tier (bare names)" if alias else "full_id (Claude model IDs)"
    console.print(f"\n[cyan]Model mapping mode:[/cyan] {mode_label}")
    console.print(f"[dim]Proxy: {proxy}[/dim]")
    model_table = Table(title="Tier -> Model ID")
    model_table.add_column("Tier", style="cyan")
    model_table.add_column("Model ID sent", style="green")
    for tier_name in ("haiku", "fable", "sonnet", "opus"):
        sent = tier_name if alias else tier_models.get(tier_name, "?")
        model_table.add_row(tier_name, sent)
    console.print(model_table)
    if alias:
        console.print("[dim]cc-switch maps each tier name to your subscription's model. "
                      "Use --alias-mode full_id to send full Claude model IDs instead.[/dim]")
    else:
        console.print("[dim]Use --model <tier>=<id> to override a tier, or "
                      "--alias-mode tier to send bare tier names for cc-switch.[/dim]")


@cli.command(name="project")
def project_cmd():
    """Show the current project's resolved identity and data isolation.

    Reveals which project name was detected, the stable origin it fingerprints
    against (git remote URL, else the repo root/CWD), and whether the name
    collided with a different project's data directory (collision detection).
    """
    from forge_council.data_dir import project_identity

    info = project_identity()
    console.print(f"[cyan]Project:[/cyan] {info['name']}")
    console.print(f"[cyan]Origin:[/cyan] {info['origin']}")
    console.print(f"[cyan]Fingerprint:[/cyan] {info['fingerprint']}")
    console.print(f"[cyan]Data dir:[/cyan] {info['data_dir']}")
    if info["collision_detected"] == "true":
        console.print("[yellow]Collision detected — this name was used by a different "
                      "project; data is isolated under the hash-disambiguated path above.[/yellow]")


@cli.command(name="audit")
@click.option("--repair", is_flag=True,
              help="Rewrite L1 positions that are planning preambles from the stored round "
                   "response, and reset the calibration of every row whose text changed.")
@click.option("--delete-unrepairable", is_flag=True,
              help="Delete L1 rows whose position is a planning preamble and whose stored "
                   "response has no recoverable stance. Destructive: back up experiences.db first.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def audit_cmd(repair: bool, delete_unrepairable: bool, as_json: bool):
    """Audit data quality across sessions and the L1 growth store.

    The audit covers every failure class that has silently degraded the growth
    loop so far, not just the 2026-10-25 planning-preamble incident:

    * planning preamble stored as the position ("Let me draft...")
    * a bare label ("## Position") with the stance in reasoning
    * any markdown heading stored as the position ("## Scope Guard")
    * leaked deliberation in reasoning_summary ("Then table. Then: ...")
    * old 200/300-char caps that cut a stance mid-sentence
    * meta-reviews that parsed to an all-empty object (silent no-op)
    * test/smoke topics that became growth data
    * roles whose calibrations have never produced a "rejected"
    * uncalibrated experiences older than a week

    ``--repair`` rebuilds text from the stored round responses.  A materially
    wrong position resets its calibration (the old outcome judged different
    text); a pure truncation extension keeps it (the old text is a prefix).
    """
    from collections import Counter, defaultdict
    # Import here, not from the module-level binding: tests and callers
    # monkeypatch ``data_dir.DEFAULT_DATA_ROOT`` to isolate the real tree.
    from forge_council.data_dir import DEFAULT_DATA_ROOT

    memory = RoleMemory()
    records = memory.all_records()

    # -- Failure classes ---------------------------------------------------
    contaminated = [r for r in records if looks_like_planning(r.get("position", ""))]
    heading_positions = [
        r for r in records if looks_like_heading_position(r.get("position", ""))
    ]
    thinking_reasoning = [
        r for r in records if looks_like_thinking(r.get("reasoning_summary", ""))
    ]
    at_old_cap = [
        r for r in records
        if len(r.get("position") or "") == 200
        or len(r.get("reasoning_summary") or "") == 300
    ]
    test_like = [r for r in records if looks_like_test_topic(r.get("topic", ""))]

    # Same failure, different shape: position is an empty label ("## Position")
    # while the stance sits at the head of reasoning_summary.
    bare_labeled: list[tuple[dict[str, Any], str, str]] = []
    for record in records:
        repaired = repair_bare_label_experience(
            record.get("position", ""), record.get("reasoning_summary", "")
        )
        if repaired:
            bare_labeled.append((record, repaired[0], repaired[1]))

    # -- Session responses (loaded once per project/session) ---------------
    _cache: dict[tuple[str, str], dict[str, str]] = {}

    def role_responses(project: str, session_id: str) -> dict[str, str]:
        key = (project, session_id)
        if key in _cache:
            return _cache[key]
        result: dict[str, str] = {}
        db_path = DEFAULT_DATA_ROOT / project / "forge_council.db"
        if project and db_path.exists():
            try:
                session = DiscussionStore(str(db_path)).load(session_id)
            except Exception as exc:  # a corrupt/legacy store must not abort the audit
                logger.warning("audit: cannot read %s: %s", db_path, exc)
                session = None
            if session and session.rounds:
                last = session.rounds[-1]
                for member in session.members:
                    text = last.responses.get(member.id, "")
                    if text:
                        result[member.role.value] = text
        _cache[key] = result
        return result

    def derive_for(record: dict[str, Any]) -> tuple[str, str] | None:
        """Re-derive a usable (position, reasoning) from the stored response."""
        text = role_responses(
            record.get("project_name", ""), record.get("session_id", "")
        ).get(record.get("role", ""))
        if not text:
            return None
        candidates: list[tuple[str, str]] = []
        if looks_like_planning(text) or looks_like_thinking(text):
            candidates.append(derive_legacy_experience_text(text))
        candidates.append(derive_experience_text(text))
        for position, reasoning in candidates:
            if (
                position
                and not looks_like_heading_position(position)
                and not looks_like_planning(position)
                and not looks_like_thinking(position)
                and not looks_like_planning(reasoning)
                and not looks_like_thinking(reasoning)
            ):
                return position, reasoning
        return None

    # -- Material repairs: wrong text -> reset calibration ------------------
    needs_rebuild = {r["id"]: r for r in contaminated}
    for record in heading_positions + thinking_reasoning:
        needs_rebuild.setdefault(record["id"], record)

    repairable: list[tuple[dict[str, Any], str, str]] = []
    unrepairable: list[dict[str, Any]] = []
    for record in needs_rebuild.values():
        derived = derive_for(record)
        if derived:
            repairable.append((record, derived[0], derived[1]))
        else:
            unrepairable.append(record)

    # Fallback for bare labels whose session response is gone: the stance is at
    # the head of reasoning_summary, which L2 already read, so no reset.
    label_fallback: list[tuple[dict[str, Any], str, str]] = []
    still_unrepairable: list[dict[str, Any]] = []
    for record in unrepairable:
        fixed = repair_bare_label_experience(
            record.get("position", ""), record.get("reasoning_summary", "")
        )
        if fixed:
            label_fallback.append((record, fixed[0], fixed[1]))
        else:
            still_unrepairable.append(record)
    unrepairable = still_unrepairable

    # -- Truncation extensions: same text, more of it -> keep calibration ---
    rebuilt_ids = {record["id"] for record, _, _ in repairable}
    rebuilt_ids |= {record["id"] for record, _, _ in label_fallback}
    extensions: list[tuple[dict[str, Any], str, str]] = []
    for record in at_old_cap:
        if record["id"] in rebuilt_ids:
            continue
        derived = derive_for(record)
        if not derived:
            continue
        old_pos = (record.get("position") or "").strip()
        old_rea = (record.get("reasoning_summary") or "").strip()
        new_pos, new_rea = derived
        same_prefix = (
            (old_pos and new_pos.startswith(old_pos[: max(20, len(old_pos) - 5)]))
            or (old_pos and old_pos.startswith(new_pos))
        )
        if not same_prefix:
            continue
        if len(new_pos) <= len(old_pos) and len(new_rea) <= len(old_rea):
            continue
        extensions.append((record, new_pos, new_rea))
        rebuilt_ids.add(record["id"])

    # -- Sessions / meta-reviews / calibration health -----------------------
    degraded: list[dict[str, Any]] = []
    empty_meta: list[dict[str, Any]] = []
    for db_path in sorted(DEFAULT_DATA_ROOT.glob("*/forge_council.db")):
        try:
            project = db_path.parent.name
            store = DiscussionStore(str(db_path))
        except Exception:
            continue
        for row in store.list_degraded():
            row["project"] = project
            degraded.append(row)
        for mr in store.load_meta_reviews(limit=1000):
            raw = mr.get("raw_response") or ""
            if raw.startswith("META_REVIEW_ERROR"):
                continue
            fields = [
                mr.get("covered_dimensions"), mr.get("skipped_dimensions"),
                mr.get("unintentional_gaps"), mr.get("blind_spot_signals"),
                mr.get("gut_feelings"), mr.get("next_suggestions"),
            ]
            if all((field or "[]") in ("[]", "") for field in fields):
                empty_meta.append({
                    "project": project,
                    "discussion_id": mr.get("discussion_id"),
                    "created_at": mr.get("created_at"),
                })

    calibrated_total = sum(1 for r in records if r.get("calibrated_at"))
    uncalibrated = [r for r in records if not r.get("calibrated_at")]
    now = datetime.now()
    stale_uncalibrated = []
    for record in uncalibrated:
        try:
            created = datetime.fromisoformat(record["created_at"])
        except (TypeError, ValueError):
            continue
        if (now - created).days >= 7:
            stale_uncalibrated.append(record)

    role_total: Counter[str] = Counter()
    role_rejected: Counter[str] = Counter()
    for record in records:
        if record.get("outcome"):
            role_total[record["role"]] += 1
            if record["outcome"] == "rejected":
                role_rejected[record["role"]] += 1
    non_discriminating = [
        role for role, total in role_total.items()
        if total >= 10 and role_rejected[role] == 0
    ]

    # -- Apply --------------------------------------------------------------
    applied = {
        "repaired": 0, "calibration_reset": 0, "deleted": 0,
        "bare_label_repaired": 0, "extended": 0,
    }
    if delete_unrepairable:
        for record in unrepairable:
            if memory.delete(record["id"]):
                applied["deleted"] += 1
    if repair:
        for record, position, reasoning in label_fallback:
            if memory.update_text(record["id"], position, reasoning):
                applied["bare_label_repaired"] += 1
        for record, position, reasoning in repairable:
            if not memory.update_text(record["id"], position, reasoning):
                continue
            applied["repaired"] += 1
            if record.get("calibrated_at") and memory.reset_calibration(record["id"]):
                applied["calibration_reset"] += 1
        for record, position, reasoning in extensions:
            if memory.update_text(record["id"], position, reasoning):
                applied["extended"] += 1

    by_project: dict[str, int] = defaultdict(int)
    for r in contaminated:
        by_project[r.get("project_name") or "<untagged>"] += 1

    if as_json:
        _write_json_text(json.dumps({
            "experiences": {
                "total": len(records),
                "calibrated": calibrated_total,
                "planning_preamble": len(contaminated),
                "heading_positions": len(heading_positions),
                "thinking_reasoning": len(thinking_reasoning),
                "truncated_at_old_cap": len(at_old_cap),
                "bare_label_positions": len(bare_labeled),
                "repairable": len(repairable),
                "repairable_from_label": len(label_fallback),
                "extendable": len(extensions),
                "unrepairable": len(unrepairable),
                "uncalibrated_backlog": len(uncalibrated),
                "stale_uncalibrated_7d": len(stale_uncalibrated),
                "test_like": len(test_like),
                "by_project": dict(by_project),
            },
            "calibration": {
                "non_discriminating_roles": non_discriminating,
                "role_totals": dict(role_total),
                "role_rejected": dict(role_rejected),
            },
            "degraded_sessions": degraded,
            "empty_meta_reviews": empty_meta,
            "repair": applied if (repair or delete_unrepairable) else None,
        }, indent=2, ensure_ascii=False))
        return

    console.print("[bold]Data quality audit[/bold]")
    console.print(f"  L1 experiences: {len(records)} (calibrated: {calibrated_total})")
    console.print(f"  Planning-preamble positions: {len(contaminated)}")
    if by_project:
        console.print("    " + ", ".join(f"{name}: {n}" for name, n in
                                          sorted(by_project.items(), key=lambda kv: -kv[1])))
    console.print(f"  Heading positions (not stances): {len(heading_positions)}")
    console.print(f"  Leaked-thinking reasoning: {len(thinking_reasoning)}")
    console.print(f"  At old 200/300 cap: {len(at_old_cap)} "
                  f"(extendable: {len(extensions)})")
    console.print(f"  Bare-label positions ('## Position'): {len(bare_labeled)}")
    console.print(f"    rebuildable from stored response: {len(repairable)}")
    console.print(f"    rebuildable from label+reasoning: {len(label_fallback)}")
    console.print(f"    extendable without recalibration: {len(extensions)}")
    console.print(f"    no stored response: {len(unrepairable)}")
    console.print(f"  Uncalibrated backlog: {len(uncalibrated)} "
                  f"(older than 7d: {len(stale_uncalibrated)})")
    console.print(f"  Test/smoke topics in growth: {len(test_like)}")
    if non_discriminating:
        console.print(f"  [yellow]Calibration without discrimination: {', '.join(non_discriminating)}[/yellow]")
        console.print("    [dim]No 'rejected' verdict despite >=10 calibrations - the outcome "
                      "signal is not separating right from wrong.[/dim]")
    console.print(f"  Empty meta-reviews (silent no-op): {len(empty_meta)}")
    for row in empty_meta[:5]:
        console.print(f"    {str(row['created_at'])[:10]} {row['project']}: "
                      f"{row['discussion_id']}")
    console.print(f"  Degraded sessions (partial/failed): {len(degraded)}")
    for row in degraded[:5]:
        console.print(f"    {row['created_at'][:10]} {row['project']}: "
                      f"{row['completion']} - {row['topic'][:50]}")
    if repair or delete_unrepairable:
        if repair:
            console.print(f"[green]Rebuilt {applied['repaired']} position(s) from stored "
                          f"responses (reset {applied['calibration_reset']}); "
                          f"{applied['bare_label_repaired']} from label+reasoning; "
                          f"extended {applied['extended']} truncated row(s) "
                          f"without resetting calibration.[/green]")
        if delete_unrepairable:
            console.print(f"[green]Deleted {applied['deleted']} unrepairable row(s).[/green]")
        if any(applied.values()):
            console.print("[dim]Re-run L2 so outcomes are judged against the repaired "
                          "text: forge-council calibrate --all[/dim]")
    elif repairable or label_fallback or extensions or unrepairable:
        console.print("[dim]Dry run. Add --repair to rewrite the text.[/dim]")


def _collect_meta_reviews(data_dir: str | None, all_projects: bool = False,
                          limit: int = 200) -> list[tuple[str, dict[str, Any]]]:
    """Load meta_reviews from the current project (default) or all projects.

    Returns a list of ``(project_name, mr_data)`` pairs. Cross-project
    aggregation lets a blind spot seen in one project inform the shared role
    registry - L2/L3 growth is cross-project, so blind-spot signals should be
    too, otherwise the same gap keeps getting re-discovered per project.
    """
    from forge_council.data_dir import DEFAULT_DATA_ROOT, detect_project_name
    from forge_council.store import DiscussionStore

    results: list[tuple[str, dict[str, Any]]] = []
    if all_projects:
        if DEFAULT_DATA_ROOT.exists():
            for proj_dir in sorted(DEFAULT_DATA_ROOT.iterdir()):
                if not proj_dir.is_dir():
                    continue
                db = proj_dir / "forge_council.db"
                if not db.exists():
                    continue
                try:
                    store = DiscussionStore(db_path=db)
                except Exception:
                    continue
                for mr in store.load_meta_reviews(limit=limit):
                    results.append((proj_dir.name, mr))
    else:
        store = _get_store(data_dir)
        for mr in store.load_meta_reviews(limit=limit):
            results.append((detect_project_name(), mr))
    return results


@cli.command(name="dimensions")
@click.option("--history", is_flag=True, help="Show dimension coverage history across recent sessions.")
@click.option("--signals", is_flag=True, help="Show blind-spot signal history.")
@click.option("--activity", is_flag=True,
              help="Show per-dimension hit-rate across all sessions; zero-hit "
                   "dimensions are marked deprecated-eligible (review: prune the "
                   "registry instead of letting it grow unchecked).")
@click.option("--all-projects", is_flag=True,
              help="Aggregate across every project's store, not just the "
                   "current one. Blind-spot signals and dimension coverage are "
                   "most meaningful cross-project (L2/L3 growth is shared).")
@click.option("--data-dir", "data_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Data directory override.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def dimensions(history: bool, signals: bool, activity: bool, all_projects: bool,
               data_dir: str | None, as_json: bool):
    """List known review dimensions and their coverage status."""
    from forge_council.roles import REVIEW_DIMENSIONS

    if signals:
        mr_pairs = _collect_meta_reviews(data_dir, all_projects, limit=20)
        if not mr_pairs:
            console.print("[dim]No meta-review data available yet.[/dim]")
            return
        # Aggregate signals across sessions
        all_signals: list[dict] = []
        for proj, mr_data in mr_pairs:
            for s in json.loads(mr_data.get("blind_spot_signals", "[]")):
                s.setdefault("_project", proj)
                all_signals.append(s)
            # Unintentional gaps are the meta-review's most actionable output;
            # they used to be stored and displayed once, then forgotten.  Surface
            # them in the same cross-project stream so a repeatedly-missed
            # dimension is visible without reading every report.
            for gap in json.loads(mr_data.get("unintentional_gaps", "[]")):
                all_signals.append({
                    "signal_type": "unintentional_gap",
                    "description": gap,
                    "severity": "medium",
                    "_project": proj,
                })
        if as_json:
            _write_json_text(json.dumps(all_signals, indent=2, ensure_ascii=False))
            return
        if all_signals:
            scope = " (all projects)" if all_projects else ""
            table = Table(title=f"Blind-Spot Signal History{scope}")
            table.add_column("Signal Type", style="cyan")
            if all_projects:
                table.add_column("Project", style="magenta")
            table.add_column("Severity", style="yellow")
            table.add_column("Description", style="white")
            for s in all_signals:
                row = [s.get("signal_type", "")]
                if all_projects:
                    row.append(s.get("_project", ""))
                row.extend([s.get("severity", ""), s.get("description", "")[:80]])
                table.add_row(*row)
            console.print(table)
        else:
            console.print("[dim]No blind-spot signals detected yet.[/dim]")
        return

    if activity:
        mr_pairs = _collect_meta_reviews(data_dir, all_projects, limit=200)
        total = len(mr_pairs)

        # Seed stats with the full registry so zero-hit dimensions are visible
        # (history mode only shows dimensions that actually appeared).
        stats: dict[str, dict[str, Any]] = {}
        for dim_key, dim_data in REVIEW_DIMENSIONS.items():
            stats[dim_key] = {
                "display_name": dim_data.get("display_name", dim_key),
                "covered": 0,
                "skipped": 0,
                "unknown": 0,
            }

        for _proj, mr_data in mr_pairs:
            for d in json.loads(mr_data.get("covered_dimensions", "[]")):
                name = d.get("name")
                if name in stats:
                    stats[name]["covered"] += 1
            for d in json.loads(mr_data.get("skipped_dimensions", "[]")):
                name = d.get("name")
                if name in stats:
                    status = d.get("status", "skipped")
                    stats[name][status] += 1

        if as_json:
            _write_json_text(json.dumps(stats, indent=2, ensure_ascii=False))
            return
        if total == 0:
            console.print("[dim]No meta-review data yet — activity will appear once discussions run.[/dim]")
            return

        scope = f"{total} sessions" + (" across all projects" if all_projects else "")
        table = Table(title=f"Dimension Activity ({scope})")
        table.add_column("Dimension", style="cyan")
        table.add_column("Covered", style="green", justify="right")
        table.add_column("Skipped", style="yellow", justify="right")
        table.add_column("Hit rate", style="white", justify="right")
        table.add_column("Signal", style="magenta")
        for name, s in sorted(stats.items(), key=lambda kv: -kv[1]["covered"]):
            rate = f"{s['covered'] / total:.0%}"
            signal = ""
            if s["covered"] == 0:
                signal = "[red]deprecated-eligible[/red]"
            elif s["skipped"] / total >= 0.5:
                signal = "[yellow]often-skipped[/yellow]"
            table.add_row(f"{s['display_name']} ({name})", str(s["covered"]),
                          str(s["skipped"]), rate, signal)
        console.print(table)
        return

    if history:
        mr_pairs = _collect_meta_reviews(data_dir, all_projects, limit=20)
        if not mr_pairs:
            console.print("[dim]No meta-review data available yet.[/dim]")
            return
        # Aggregate dimension coverage across sessions
        dim_stats: dict[str, dict[str, int]] = {}
        for _proj, mr_data in mr_pairs:
            for d in json.loads(mr_data.get("covered_dimensions", "[]")):
                name = d.get("name", "unknown")
                if name not in dim_stats:
                    dim_stats[name] = {"covered": 0, "skipped": 0, "unknown": 0}
                dim_stats[name]["covered"] += 1
            for d in json.loads(mr_data.get("skipped_dimensions", "[]")):
                name = d.get("name", "unknown")
                if name not in dim_stats:
                    dim_stats[name] = {"covered": 0, "skipped": 0, "unknown": 0}
                status = d.get("status", "skipped")
                if status in dim_stats[name]:
                    dim_stats[name][status] += 1
        if as_json:
            _write_json_text(json.dumps(dim_stats, indent=2, ensure_ascii=False))
            return
        if dim_stats:
            scope = " (all projects)" if all_projects else ""
            table = Table(title=f"Dimension Coverage History{scope}")
            table.add_column("Dimension", style="cyan")
            table.add_column("Covered", style="green", justify="right")
            table.add_column("Skipped", style="yellow", justify="right")
            table.add_column("Unknown", style="red", justify="right")
            for name, stats in sorted(dim_stats.items()):
                table.add_row(name, str(stats["covered"]), str(stats["skipped"]), str(stats["unknown"]))
            console.print(table)
        else:
            console.print("[dim]No dimension coverage data available yet.[/dim]")
        return

    # Default: list known dimensions
    if as_json:
        _write_json_text(json.dumps(REVIEW_DIMENSIONS, indent=2, ensure_ascii=False))
        return

    table = Table(title="Known Review Dimensions")
    table.add_column("Dimension", style="cyan")
    table.add_column("Display Name", style="white")
    table.add_column("Description", style="dim")
    table.add_column("Default Roles", style="dim")
    for name, info in REVIEW_DIMENSIONS.items():
        display = info.get("display_name", name)
        desc = info.get("description", "")[:60]
        roles = ", ".join(info.get("default_roles", []))
        table.add_row(name, display, desc, roles)
    console.print(table)


@cli.command(name="dimension-add")
@click.argument("name")
@click.option("--display-name", "-d", required=True, help="Human-readable dimension name.")
@click.option("--description", required=True, help="What this dimension covers.")
@click.option("--roles", "-r", default="", help="Comma-separated default roles for this dimension.")
@click.option("--data-dir", "data_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Data directory override.")
def dimension_add(name: str, display_name: str, description: str, roles: str, data_dir: str | None):
    """Add a custom review dimension to the project's overrides."""
    import yaml as _yaml

    project_dir = resolve_data_dir(data_dir)
    override_file = project_dir / "role_overrides.yaml"

    # Load existing overrides
    data: dict = {}
    if override_file.exists():
        try:
            data = _yaml.safe_load(override_file.read_text(encoding="utf-8")) or {}
        except Exception:
            data = {}

    # Ensure REVIEW_DIMENSIONS key exists
    data.setdefault("REVIEW_DIMENSIONS", {})

    # Parse roles
    role_list = [r.strip() for r in roles.split(",") if r.strip()] if roles else []

    # Add dimension
    data["REVIEW_DIMENSIONS"][name] = {
        "display_name": display_name,
        "description": description,
        "default_roles": role_list,
    }

    # Write back
    override_file.parent.mkdir(parents=True, exist_ok=True)
    override_file.write_text(
        _yaml.dump(data, default_flow_style=False, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    console.print(f"[green]Added dimension '{name}' to project overrides.[/green]")
    console.print(f"[dim]  Display name: {display_name}[/dim]")
    console.print(f"[dim]  Description: {description}[/dim]")
    if role_list:
        console.print(f"[dim]  Default roles: {', '.join(role_list)}[/dim]")
    console.print(f"[dim]  Override file: {override_file}[/dim]")


@cli.command(name="history")
@click.option("--limit", "-n", default=10, help="Number of discussions to show.")
@click.option("--id", "discussion_id", help="Show full discussion by ID.")
@click.option("--data-dir", "data_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Directory for ForgeCouncil data. Defaults to ~/.forge-council/projects/<project-name>/.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def history(limit: int, discussion_id: str | None, data_dir: str | None, as_json: bool):
    """View saved discussion history."""
    store = _get_store(data_dir)
    if discussion_id:
        session = store.load(discussion_id)
        if session is None:
            console.print(f"[red]Discussion '{discussion_id}' not found.[/red]")
            sys.exit(1)
        if as_json:
            _print_json(session, project=resolve_data_dir(data_dir).name)
        else:
            console.print(f"[bold cyan]Topic:[/bold cyan] {session.topic}")
            console.print(f"[dim]ID: {session.id} | Mode: {session.mode} | "
                          f"Date: {session.created_at.isoformat()}[/dim]\n")
            _print_results(session)
        return

    recent = store.list_recent(limit=limit)
    if not recent:
        console.print("[yellow]No discussions found. Run forge-council discuss first.[/yellow]")
        return
    if as_json:
        _write_json_text(json.dumps(recent, indent=2, ensure_ascii=False))
        return

    table = Table(title=f"Recent Discussions (showing {len(recent)})")
    table.add_column("ID", style="dim")
    table.add_column("Topic", style="cyan")
    table.add_column("Rounds", justify="right")
    table.add_column("Date", style="dim")
    for d in recent:
        date = d.get("created_at", "")[:19]
        table.add_row(d["id"][:8], d["topic"][:60], str(d.get("rounds_count", 0)), date)
    console.print(table)
    console.print("\n[dim]Use 'forge-council history --id <id>' to view a discussion.[/dim]")


@cli.command(name="report")
@click.option("--id", "discussion_id", required=True, help="Discussion ID to re-render.")
@click.option("--out", "-o", "output", type=click.Path(dir_okay=False),
              help="Where to write it. Defaults to <data>/reports/<date>_<id>.md")
@click.option("--data-dir", "data_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Directory for ForgeCouncil data. Defaults to ~/.forge-council/projects/<project-name>/.")
def report(discussion_id: str, output: str | None, data_dir: str | None):
    """Re-render a discussion's Markdown report from the store.

    A report is derived output - the same session rendered again - so the migration
    payload stopped carrying reports/*.md (they were 1.2 MB of the 12.5 MB session
    layer, duplicating sessions/*.md in a different layout). This is how one comes
    back: after a restore, or for a session that was stored without an --output.
    """
    store = _get_store(data_dir)
    session = store.load(discussion_id)
    if session is None:
        console.print(f"[red]Discussion '{discussion_id}' not found.[/red]")
        sys.exit(1)
    if not output:
        report_dir = resolve_data_dir(data_dir) / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        output = str(report_dir / f"{session.created_at.strftime('%Y%m%d')}_{session.id}.md")
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    _save_report(session, Path(output))
    console.print(f"[green]Report written:[/green] {output}")


@cli.command(name="scan")
@click.argument("project_path", type=click.Path(exists=True))
@click.option("--tool", "-t", type=click.Choice(["auto", "tach", "basic"]), default="auto",
              help="Scanner to use (default: auto-detect).")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def scan(project_path: str, tool: str, as_json: bool):
    """Scan a project for architecture health."""
    from forge_council.scanner import scan_project, ScannerResult
    console.print(f"[dim]Scanning: {project_path}[/dim]")
    result = scan_project(project_path, tool=tool if tool != "auto" else None)
    if as_json:
        _write_json_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        return
    if result.errors:
        console.print("[red]Errors:[/red]")
        for err in result.errors:
            console.print(f"  [red]![/red] {err}")
    if result.warnings:
        console.print(f"\n[yellow]Warnings:[/yellow]")
        for w in result.warnings:
            console.print(f"  [yellow]-[/yellow] {w}")
    if result.info:
        console.print(f"\n[cyan]Info:[/cyan]")
        for info in result.info:
            console.print(f"  [cyan]*[/cyan] {info}")
    if not result.errors and not result.warnings:
        console.print("[green]No issues found. Architecture looks clean.[/green]")


@cli.command(name="migrate")
@click.argument("source_dir", type=click.Path(exists=True, file_okay=False))
@click.option("--project-name", "-p", default=None,
              help="Target project name (default: auto-detect from CWD).")
@click.option("--dry-run", is_flag=True, help="Preview what would be migrated without copying.")
def migrate(source_dir: str, project_name: str | None, dry_run: bool):
    """Migrate data from a legacy .forge-council/ directory to centralized storage.

    Copies the SQLite database and session reports from the old per-project
    ``.forge-council/`` directory to the new centralized location at
    ``~/.forge-council/projects/<project-name>/``.
    """
    import shutil

    source = Path(source_dir).resolve()
    target = resolve_data_dir(project_name=project_name)

    source_db = source / "forge_council.db"
    source_sessions = source / "sessions"

    if not source_db.exists():
        console.print(f"[red]No forge_council.db found in {source}[/red]")
        sys.exit(1)

    target_db = target / "forge_council.db"
    target_sessions = target / "sessions"

    if dry_run:
        console.print(f"[cyan]Dry run — would migrate:[/cyan]")
        console.print(f"  DB:  {source_db} → {target_db}")
        if source_sessions.exists():
            count = len(list(source_sessions.iterdir()))
            console.print(f"  Sessions: {source_sessions}/ → {target_sessions}/ ({count} files)")
        return

    # Migrate database
    if target_db.exists():
        console.print(f"[yellow]Target DB already exists: {target_db}[/yellow]")
        console.print("[yellow]Skipping DB migration to avoid overwriting. "
                      "Merge manually if needed.[/yellow]")
    else:
        shutil.copy2(source_db, target_db)
        console.print(f"[green]Migrated DB: {source_db} → {target_db}[/green]")

    # Migrate sessions
    if source_sessions.exists():
        target_sessions.mkdir(parents=True, exist_ok=True)
        migrated = 0
        for f in source_sessions.iterdir():
            if f.is_file():
                dest = target_sessions / f.name
                if not dest.exists():
                    shutil.copy2(f, dest)
                    migrated += 1
        console.print(f"[green]Migrated {migrated} session reports → {target_sessions}/[/green]")

    console.print(f"\n[bold]Migration complete.[/bold] Data now at: {target}")
    console.print(f"[dim]You can delete the old directory: {source}[/dim]")


# ─── Growth baseline (L1 experiences + L3 overrides) ───────────────────────────
#
# The accumulated growth lives in ~/.forge-council/growth/, which is not in git.
# These three commands publish it into the repo's growth/ directory and absorb
# what another machine published, so `git pull` upgrades the council instead of
# merely restoring it.  See forge_council/growth_sync.py for the merge rules.


def _resolve_baseline_dir(baseline_dir: str | None) -> Path:
    from forge_council.growth_sync import default_baseline_dir

    return Path(baseline_dir).resolve() if baseline_dir else default_baseline_dir()


def _emit_json(data: dict) -> None:
    """Write machine-readable output straight to stdout.

    Not through ``console``: Rich wraps at the terminal width, and a wrapped
    line is no longer JSON.  Same convention as ``discuss --json``.
    """
    sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


@cli.command(name="growth-status")
@click.option("--dir", "baseline_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Baseline directory (default: <repo>/growth).")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def growth_status(baseline_dir: str | None, as_json: bool):
    """Compare local growth against the repo baseline.

    Shows what a pull would bring in and what a push would publish. This is
    the command that tells you whether pulling is an upgrade.
    """
    from forge_council.growth_sync import (
        BASELINE_EXPERIENCES,
        BASELINE_OVERRIDES,
        read_baseline_experiences,
        read_overrides,
    )

    root = _resolve_baseline_dir(baseline_dir)
    memory = RoleMemory()
    local_exp = {r["id"] for r in memory.all_records()}
    base_exp = set(read_baseline_experiences(root / BASELINE_EXPERIENCES))

    live_doc = read_overrides(resolve_growth_overrides_path())
    base_doc = read_overrides(root / BASELINE_OVERRIDES)
    local_roles = set((live_doc.get("ROLE_PERSPECTIVES") or {}).keys())
    base_roles = set((base_doc.get("ROLE_PERSPECTIVES") or {}).keys())

    if as_json:
        _emit_json({
            "baseline_dir": str(root),
            "experiences": {
                "local": len(local_exp),
                "baseline": len(base_exp),
                "only_local": sorted(local_exp - base_exp),
                "only_baseline": sorted(base_exp - local_exp),
            },
            "evolved_roles": {
                "local": sorted(local_roles),
                "baseline": sorted(base_roles),
                "only_local": sorted(local_roles - base_roles),
                "only_baseline": sorted(base_roles - local_roles),
            },
        })
        return

    console.print(f"[bold]Growth baseline[/bold] {root}")
    if not root.is_dir():
        console.print("[yellow]No baseline directory yet — run growth-export to create it.[/yellow]")

    table = Table(show_header=True, header_style="bold")
    table.add_column("", style="cyan")
    table.add_column("local", justify="right")
    table.add_column("baseline", justify="right")
    table.add_column("pull would add", justify="right", style="green")
    table.add_column("push would add", justify="right", style="yellow")
    table.add_row(
        "L1 experiences",
        str(len(local_exp)),
        str(len(base_exp)),
        str(len(base_exp - local_exp)),
        str(len(local_exp - base_exp)),
    )
    table.add_row(
        "L3 evolved roles",
        str(len(local_roles)),
        str(len(base_roles)),
        str(len(base_roles - local_roles)),
        str(len(local_roles - base_roles)),
    )
    console.print(table)

    if base_roles - local_roles:
        console.print(f"[green]Baseline has evolution this machine lacks:[/green] "
                      f"{', '.join(sorted(base_roles - local_roles))}")
        console.print("[dim]Run: forge-council growth-import[/dim]")
    if local_roles - base_roles:
        console.print(f"[yellow]Local has evolution the baseline lacks:[/yellow] "
                      f"{', '.join(sorted(local_roles - base_roles))}")
        console.print("[dim]Run: forge-council growth-export  (then commit growth/)[/dim]")


@cli.command(name="growth-export")
@click.option("--dir", "baseline_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Baseline directory (default: <repo>/growth).")
@click.option("--prune", is_flag=True,
              help="Make the baseline mirror this machine exactly. Without it the "
                   "export is a union, so a baseline-only record from another "
                   "machine is never dropped.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def growth_export(baseline_dir: str | None, prune: bool, as_json: bool):
    """Publish local growth into the repo's growth/ baseline."""
    from forge_council.growth_sync import (
        BASELINE_EXPERIENCES,
        BASELINE_OVERRIDES,
        export_experiences,
        export_overrides,
    )

    root = _resolve_baseline_dir(baseline_dir)
    root.mkdir(parents=True, exist_ok=True)

    exp = export_experiences(RoleMemory(), root / BASELINE_EXPERIENCES, prune=prune)
    ovr = export_overrides(resolve_growth_overrides_path(), root / BASELINE_OVERRIDES)

    if as_json:
        _emit_json({"experiences": exp.to_dict(), "overrides": ovr.to_dict()})
        return

    console.print(f"[bold]Exported[/bold] → {root}")
    console.print(f"  L1 experiences: {exp.exp_only_local} new, "
                  f"{exp.exp_unchanged} unchanged"
                  + ("" if prune else f", {exp.exp_only_baseline} baseline-only kept"))
    console.print(f"  L3 evolved roles: {len(ovr.roles_local)} published"
                  + (f", {len(ovr.roles_only_local)} new"
                     if ovr.roles_only_local else ""))
    for conflict in ovr.conflicts:
        console.print(f"  [yellow]conflict[/yellow] {conflict}: not mergeable, "
                      f"left side kept — review by hand")

    if prune:
        console.print("[yellow]--prune: baseline now mirrors this machine; records "
                      "only the baseline had were dropped.[/yellow]")
    console.print("\n[dim]Publish with: git add growth && git commit[/dim]")


@cli.command(name="growth-import")
@click.option("--dir", "baseline_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Baseline directory (default: <repo>/growth).")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def growth_import(baseline_dir: str | None, as_json: bool):
    """Absorb the repo's growth baseline into this machine.

    Union only: nothing local is removed, and a local evolution is never
    overwritten by a pulled one. The overrides file is backed up first.
    """
    import shutil
    from datetime import datetime as _datetime

    from forge_council.growth_sync import (
        BASELINE_EXPERIENCES,
        BASELINE_OVERRIDES,
        import_experiences,
        import_overrides,
        merge_overrides,
        read_overrides,
    )

    root = _resolve_baseline_dir(baseline_dir)
    if not root.is_dir():
        console.print(f"[yellow]No baseline at {root} — nothing to import.[/yellow]")
        return

    live_overrides = resolve_growth_overrides_path()

    # Back up only when the merge would actually rewrite the file: an import
    # that changes nothing should leave no droppings behind.
    backup = None
    live_doc = read_overrides(live_overrides)
    merged_doc, _ = merge_overrides(live_doc, read_overrides(root / BASELINE_OVERRIDES))
    if live_overrides.is_file() and merged_doc != live_doc:
        stamp = _datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = live_overrides.with_name(f"{live_overrides.name}.bak-{stamp}")
        shutil.copy2(live_overrides, backup)

    exp = import_experiences(RoleMemory(), root / BASELINE_EXPERIENCES)
    ovr = import_overrides(root / BASELINE_OVERRIDES, live_overrides)

    if as_json:
        _emit_json({
            "baseline_dir": str(root),
            "experiences": exp.to_dict(),
            "overrides": ovr.to_dict(),
            "backup": str(backup) if backup else None,
        })
        return

    console.print(f"[bold]Imported[/bold] ← {root}")
    console.print(f"  L1 experiences: {exp.exp_inserted} new, "
                  f"{exp.exp_updated} newly calibrated, {exp.exp_unchanged} already present")
    if ovr.roles_only_baseline:
        console.print(f"  L3 evolved roles gained: {', '.join(ovr.roles_only_baseline)}")
    elif not ovr.written:
        console.print("  L3 evolved roles: already up to date")
    for conflict in ovr.conflicts:
        console.print(f"  [yellow]conflict[/yellow] {conflict}: not mergeable, "
                      f"kept local — review by hand")
    if backup:
        console.print(f"[dim]Local overrides backed up to {backup}[/dim]")


def main():
    # Surface library warnings (e.g. the relative --data-dir deprecation in
    # data_dir.resolve_data_dir) on stderr so CLI users see them.
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    cli()


if __name__ == "__main__":
    main()
