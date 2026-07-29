"""ForgeCouncil CLI — Multi-model council for technical decisions."""

from __future__ import annotations

import ast
import asyncio
import json
import sys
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
from forge_council.config import get_defaults, get_proxy_url
from forge_council.data_dir import resolve_data_dir, resolve_db_path, detect_project_name
from forge_council.engine import CouncilEngine, ModelTier
from forge_council.evolution import EvolutionEngine, EvolutionReport, EvolutionWriter
from forge_council.members import auto_select_roster
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, DiscussionSession
from forge_council.store import DiscussionStore

console = Console()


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
    store = _get_store(data_dir)
    memory = RoleMemory()  # Shared cross-project growth DB
    engine = CouncilEngine(proxy_url=proxy_url, memory=memory, memory_limit=defaults.get("memory_limit", 3))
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
# Tier 1: always excluded (build artifacts, caches, env dirs)
_CONTEXT_EXCLUDE_DIRS = frozenset({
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

# Directories that are vendor/third-party (shown with [vendor] tag)
_VENDOR_DIR_NAMES = frozenset({
    "vendor", "third_party", "external", "3rdparty", "deps",
    "submodules", "vendored",
})

# Directories that are archived/dead (shown with [archived] tag)
_ARCHIVE_DIR_NAMES = frozenset({
    "_archive", "archive", "archived", "_deprecated", "deprecated",
    "legacy", "old", "backup", "_backup",
})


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

    Resolution order:
      1. Hardcoded _CONTEXT_EXCLUDE_DIRS (always excluded)
      2. --exclude CLI option (extra_excludes)
      3. Git submodules (parsed from .gitmodules)
      4. .forgeignore file in project root (user-defined exclusions)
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
    # Step 4: .forgeignore rules
    ignore_rules = _load_forgeignore(root)
    if ignore_rules:
        rel_str = str(rel)
        for pattern in ignore_rules:
            if _match_forgeignore_pattern(rel_str, pattern):
                return True
    return False


def _load_forgeignore(root: Path) -> list[str] | None:
    """Load .forgeignore rules from project root, cached per root path.

    .forgeignore follows .gitignore syntax:
      - Lines starting with # are comments
      - Blank lines are ignored
      - Patterns are matched against relative paths
      - A pattern without / matches any path component
      - A pattern ending with / matches directories only
      - A pattern starting with / is anchored to root
      - ! prefix negates (un-excludes a previously excluded pattern)
    """
    global _forgeignore_cache
    forgeignore_path = root / ".forgeignore"
    if not forgeignore_path.exists():
        return None

    root_key = str(root)
    if _forgeignore_cache and _forgeignore_cache[0] == root_key:
        mtime = _forgeignore_cache[1]
        try:
            current_mtime = forgeignore_path.stat().st_mtime
            if current_mtime == mtime:
                return _forgeignore_cache[2]
        except OSError:
            return _forgeignore_cache[2]

    try:
        mtime = forgeignore_path.stat().st_mtime
        content = forgeignore_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    rules: list[str] = []
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        rules.append(line)

    _forgeignore_cache = (root_key, mtime, rules)
    return rules


# Cache: (root_key, mtime, rules)
_forgeignore_cache: tuple[str, float, list[str]] | None = None


def _match_forgeignore_pattern(rel_path: str, pattern: str) -> bool:
    """Match a relative path against a .forgeignore pattern.

    Simplified .gitignore-style matching:
      - pattern without slash → match any path component (directory name)
      - pattern with leading slash → anchored to root
      - pattern ending with slash → only match directories (path ends with /)
      - ! prefix → negation (un-exclude)
    """
    import fnmatch

    # Negation patterns
    negate = False
    if pattern.startswith("!"):
        negate = True
        pattern = pattern[1:]

    # Directory-only patterns
    dir_only = False
    if pattern.endswith("/"):
        dir_only = True
        pattern = pattern.rstrip("/")

    # Anchored patterns (leading /)
    anchored = False
    if pattern.startswith("/"):
        anchored = True
        pattern = pattern.lstrip("/")

    # For anchored patterns, match against full relative path
    if anchored:
        match = fnmatch.fnmatch(rel_path, pattern) or fnmatch.fnmatch(rel_path, pattern + "/**")
    else:
        # For unanchored patterns, match against any path component
        parts = rel_path.replace("\\", "/").split("/")
        # Direct component match (e.g., "FinRL" matches FinRL directory)
        match = any(fnmatch.fnmatch(part, pattern) for part in parts)
        # Also match as a path prefix (e.g., "FinRL" matches "FinRL/docs/guide.md")
        if not match:
            for part in parts:
                if fnmatch.fnmatch(part, pattern):
                    match = True
                    break

    # Negate if pattern started with !
    if negate:
        return not match
    return match


def _collect_project_context(project_path: str, extra_excludes: set[str] | None = None) -> str:
    """Collect code context from a project directory for ForgeCouncil experts.

    Reads key files (entry points, configs, core modules) and returns
    a structured summary that gets injected into the discussion topic.

    Security: All file paths are resolved and verified to be within the
    project root. Common non-source directories (node_modules, .git, etc.)
    are excluded. Sensitive files (keys, tokens, .env) are never included.

    Exclusion layers (in order):
      1. Hardcoded _CONTEXT_EXCLUDE_DIRS (vendor, archive, build, etc.)
      2. --exclude CLI option (extra_excludes)
      3. Git submodules (parsed from .gitmodules)
      4. .forgeignore rules (user-defined, similar to .gitignore)
    """
    root = Path(project_path).resolve()
    if not root.is_dir():
        return ""

    # Parse git submodules for exclusion
    submodule_dirs = _parse_git_submodules(root)

    sections: list[str] = []
    sections.append(f"### 项目路径\n`{project_path}`\n")
    sections.append(f"### 目录结构")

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
            elif d.name in extra_excludes if extra_excludes else False:
                dir_lines.append(f"- {d.name}/ [excluded — excluded from context]")
            else:
                dir_lines.append(f"- {d.name}/")
        sections.append("\n".join(dir_lines))
    except OSError:
        sections.append("(无法读取目录)")

    # Collect key files by pattern
    sections.append(f"\n### 关键文件内容")
    files_collected = 0
    total_bytes = 0

    for pattern, label, max_files in _CONTEXT_GATHERERS:
        if files_collected >= _MAX_FILES or total_bytes >= _MAX_TOTAL_BYTES:
            break
        matched = sorted(root.glob(pattern))[:max_files]
        for filepath in matched:
            if files_collected >= _MAX_FILES or total_bytes >= _MAX_TOTAL_BYTES:
                break
            # Security: verify path is within root and not excluded
            if not _is_safe_within_root(filepath, root):
                continue
            if _should_exclude(filepath, root, submodule_dirs, extra_excludes):
                continue
            if _is_sensitive(filepath, root):
                continue
            try:
                content = filepath.read_text(encoding="utf-8", errors="replace")
                if len(content) > _MAX_FILE_BYTES:
                    content = content[:_MAX_FILE_BYTES] + f"\n\n... (截断，共 {len(content)} 字节)"
                rel = filepath.relative_to(root)
                sections.append(f"\n---\n**{label}** `{rel}`:\n```\n{content}\n```")
                files_collected += 1
                total_bytes += len(content)
            except (OSError, UnicodeDecodeError):
                continue

    if files_collected == 0:
        return ""

    return "\n".join(sections)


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

    def __init__(self, topic: str, members: list[AgentRole], rounds: int):
        self.topic = topic
        self.members = members
        self.total_rounds = rounds
        self._phase = "starting"
        self._detail = ""
        self.session_rounds = 0

    def _render(self) -> Panel:
        member_names = ", ".join(m.value for m in self.members)
        if self._phase == "member_call":
            lines = [
                Text.assemble(("Round ", "dim"), (f"{len(self.session_rounds) + 1}/{self.total_rounds}", "bold yellow")),
                Text.assemble(("Querying ", "dim"), (self._detail, "bold cyan")),
                Text.assemble(("Members: ", "dim"), (member_names, "white")),
            ]
            spinner = Spinner("dots", style="blue")
            content = Text.assemble(Text("\n\n"), spinner, Text("  "), lines[0], Text("\n"), lines[1], Text("\n"), lines[2], Text("\n\n"))
        elif self._phase == "synthesizing":
            content = Text.assemble(Text("\n\n"), Spinner("dots", style="green"), Text("  "),
                Text("Synthesizing council recommendation...", style="bold green"),
                Text("\n"), Text(f"Members: {member_names}", style="dim"), Text("\n\n"))
        elif self._phase == "done":
            content = Text("\n")
        else:
            content = Text.assemble(Text("\n\n"), Text(f"Topic: {self.topic}", style="bold cyan"),
                Text(f"\nRounds: {self.total_rounds} | Members: {member_names}"), Text("\n\n"))
        return Panel(content, title="[bold]ForgeCouncil[/bold]", border_style="blue")

    def __call__(self, phase: str, detail: str) -> None:
        self._phase = phase
        self._detail = detail
        if phase == "round_complete":
            self.session_rounds += 1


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
            lines.append("   → Add a .forgeignore file to exclude vendor/archive directories")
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

    # Always suggest .forgeignore if --project was used
    if project_path:
        lines.append("")
        lines.append("2. [cyan]Optimize project context:[/cyan]")
        lines.append("   → Create .forgeignore in project root (similar to .gitignore)")
        lines.append("   → Exclude vendor/, _archive/, third_party/ directories")
        lines.append("   → Example: echo 'vendor/' >> .forgeignore")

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
            lines.append("  → Create .forgeignore to exclude vendor/archive/third-party directories")
            lines.append("  → Or use --context instead of --project to inject only relevant files")

    # Diagnose: all members failed (API issue)
    if total_responses == 0 and total_errors > 0:
        lines.append("• [yellow]All experts failed[/yellow] — likely an API connectivity issue")
        lines.append("  → Verify cc-switch proxy is running at http://127.0.0.1:15721")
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
    lines.append(session.synthesis)
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    console.print(f"[green]Report saved to {path}[/green]")


def _print_json(session: DiscussionSession):
    member_count = len(session.members)
    round_count = len(session.rounds)
    data: dict[str, Any] = {
        "summary": {"experts": member_count, "rounds": round_count,
                     "roles": [m.role.value for m in session.members],
                     "description": f"{member_count} experts, {round_count} rounds"},
        "id": session.id, "topic": session.topic, "mode": session.mode,
        "members": [{"id": m.id, "role": m.role.value, "model": m.model.model_id, "perspective": m.perspective}
                    for m in session.members],
        "rounds": [{"round": r.round_number, "responses": r.responses, "errors": r.errors}
                    for r in session.rounds],
        "success": bool(session.synthesis),
        "synthesis": session.synthesis,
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
@click.option("--roles", "-r", multiple=True,
              default=["SystemArchitect", "SoftwareDeveloper", "TheOpponent"],
              help="Council member roles, comma-separated.")
@click.option("--rounds", "-n", default=None, type=int, help="Number of discussion rounds (default from config).")
@click.option("--tier", "-t", type=click.Choice(["haiku", "fable", "sonnet", "opus", "fast", "strong"]), default=None,
              help="Model tier: haiku/fable/sonnet/opus (CC Switch models). Legacy: fast=sonnet, strong=opus. Default: fable (role defaults apply).")
@click.option("--output", "-o", type=click.Path(), help="Save discussion to markdown file.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
@click.option("--quiet", "-q", is_flag=True, help="Minimal output.")
@click.option("--context", "context_text", default=None, help="Additional context (code, project info) to inject into the discussion. Pipe with - to read from stdin.")
@click.option("--project", "project_path", type=click.Path(exists=True), help="Project path to auto-collect code context from. CLI will read key files and inject them as context for experts.")
@click.option("--exclude", "exclude_dirs", multiple=True,
              help="Additional directories to exclude from --project context (comma-separated). "
                   "Example: --exclude FinRL,vendor/_archive. Also supported via .forgeignore file.")
@click.option("--triggered-by", hidden=True, help="Internal: who triggered this discussion.")
@click.option("--auto-calibrate", "auto_calibrate", is_flag=True,
              help="Automatically calibrate all experts after the discussion (L2).")
@click.option("--auto-evolve", "auto_evolve", is_flag=True,
              help="After calibration, automatically evolve experts that qualify (L3).")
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
def discuss(topic: str, roles: tuple[str, ...], rounds: int | None, tier: str | None,
            output: str | None, as_json: bool, quiet: bool, context_text: str | None,
            project_path: str | None, exclude_dirs: tuple[str, ...], triggered_by: str | None, auto_calibrate: bool, auto_evolve: bool,
            data_dir: str | None, council_type: str | None, session_mode: str | None,
            persist_only: bool, synthesis_text: str | None, member_responses_json: str | None):
    """Run a council discussion on TOPIC."""
    if len(topic) > 2000:
        console.print("[red]Topic too long (max 2000 characters).[/red]")
        sys.exit(1)
    if not topic.strip():
        console.print("[red]Topic cannot be empty.[/red]")
        sys.exit(1)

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
        raw_role_strs = list(roles)
        auto_roster = any(r.lower() == "auto" for r in raw_role_strs)
        using_default_roles = raw_role_strs == ["SystemArchitect", "SoftwareDeveloper", "TheOpponent"]

        if council_type and using_default_roles:
            parsed_roles = COUNCIL_TYPE_ROSTERS.get(council_type, _parse_roles(raw_role_strs))
        elif auto_roster:
            parsed_roles, _, _ = auto_select_roster(topic)
        else:
            parsed_roles = _parse_roles(raw_role_strs)

        effective_mode = session_mode or "standard"
        session = engine.build_session(topic, parsed_roles, default_tier=ModelTier(tier or "fable"), auto_roster=auto_roster)
        session.mode = effective_mode
        session.synthesis = synthesis_text

        # Persist to store + memory (L1 experience recording)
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

            _get_store(data_dir).save(session)
        except Exception as e:
            console.print(f"[yellow]Warning: failed to save session: {e}[/yellow]")

        # Record experiences for each role (L1) — works because we added
        # a fake round above when member-responses are available.
        if memory is not None:
            engine._record_experiences(session)

        if not as_json:
            console.print(f"[green]Persisted discussion: {session.id[:8]}[/green]")
            console.print(f"[dim]  Roles: {', '.join(m.role.value for m in session.members)}[/dim]")
            console.print(f"[dim]  Synthesis: {synthesis_text[:100]}{'...' if len(synthesis_text) > 100 else ''}[/dim]")
        else:
            console.print(json.dumps({
                "id": session.id,
                "topic": session.topic,
                "mode": session.mode,
                "roles": [m.role.value for m in session.members],
                "synthesis_length": len(synthesis_text),
                "persisted": True,
            }, indent=2, ensure_ascii=False))

        print(f"FORGE_COUNCIL_DONE=persisted", file=sys.stderr, flush=True)
        return

    # Step 0: Collect context from project files (auto mode)
    if project_path:
        if not quiet:
            console.print(f"[dim]Collecting context from {project_path}...[/dim]")
        # Parse --exclude into a set of directory names
        extra_excludes: set[str] = set()
        for ex_str in exclude_dirs:
            for part in ex_str.split(","):
                part = part.strip().strip("/")
                if part:
                    extra_excludes.add(part)
        project_context = _collect_project_context(project_path, extra_excludes=extra_excludes)
        if project_context:
            if context_text:
                context_text = context_text + "\n\n" + project_context
            else:
                context_text = project_context
            if not quiet:
                console.print(f"[dim]Context collected: {len(project_context)} chars from project files.[/dim]")

    # Step 0b: Inject explicit context into topic if provided
    if context_text:
        if context_text == '-':
            context_text = sys.stdin.read()
        context_block = f"\n\n## 上下文（由调用方注入）\n{context_text}\n"
        topic = topic + context_block

    defaults = get_defaults()
    rounds = rounds or defaults.get("default_rounds", 3)
    tier = tier or "fable"

    if triggered_by:
        safe = triggered_by.replace("\n", "").replace("\r", "")[:64]
        print(f"FORGE_COUNCIL_TRIGGER={safe}", file=sys.stderr, flush=True)

    raw_role_strs = list(roles)
    auto_roster = any(r.lower() == "auto" for r in raw_role_strs)
    using_default_roles = raw_role_strs == ["SystemArchitect", "SoftwareDeveloper", "TheOpponent"]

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
    session = engine.build_session(topic, parsed_roles, default_tier=ModelTier(tier), auto_roster=auto_roster)
    session.mode = effective_mode
    effective_roles = parsed_roles if parsed_roles else session.members

    if auto_roster and not as_json:
        _, _, rationale = auto_select_roster(topic)
        console.print(f"[dim]Auto-selected experts: {rationale}[/dim]\n")

    if not as_json:
        role_values = [r.value for r in effective_roles]
        _print_header(topic, role_values, rounds, tier)

    use_spinner = not as_json and not quiet
    progress = ProgressDisplay(topic, effective_roles, rounds)

    try:
        if use_spinner:
            with Live(progress._render, console=console, refresh_per_second=4, transient=True):
                session, success = _run_discuss_with_progress(engine, session, rounds, on_progress=progress)
        else:
            session, success = _run_discuss_with_progress(engine, session, rounds)
    except Exception as e:
        console.print(f"[red]Error during discussion: {e}[/red]")
        _print_error_guidance(e, project_path, data_dir)
        print(f"FORGE_COUNCIL_DONE=failed error={e}", file=sys.stderr, flush=True)
        sys.exit(1)

    status = "success" if success else "failed"
    error_detail = ""
    if not success:
        for rnd in session.rounds:
            if len(rnd.errors) == len(rnd.responses) and rnd.errors:
                error_detail = " all_members_failed"
                break
        # Provide actionable guidance when discussion fails
        _print_failure_guidance(session, project_path, data_dir)
    print(f"FORGE_COUNCIL_DONE={status}{error_detail}", file=sys.stderr, flush=True)

    # Emit checkpoint markers for interactive modes — skill layer can use
    # these to pause and ask the user for additional context before continuing.
    if effective_mode in ("checkpoint", "interactive") and success:
        print(f"FORGE_COUNCIL_MODE={effective_mode}", file=sys.stderr, flush=True)

    try:
        _get_store(data_dir).save(session)
    except Exception as e:
        console.print(f"[yellow]Warning: failed to save session: {e}[/yellow]")

    if defaults.get("save_reports", True) and not output:
        # Reports go into the data directory's sessions/ subfolder
        report_dir = resolve_data_dir(data_dir) / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        output = str(report_dir / f"{session.created_at.strftime('%Y%m%d')}_{session.id}.md")

    if output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        _save_report(session, Path(output))

    if as_json:
        _print_json(session)
    else:
        _print_results(session)

    # ── Auto-calibrate (L2) ──────────────────────────────────────────────────
    if auto_calibrate:
        _run_auto_calibrate(data_dir, session.id, as_json)

    if auto_evolve:
        _run_auto_evolve(data_dir, as_json, dry_run=True)  # auto-evolve is dry-run only; use --apply for writes


def _run_auto_calibrate(data_dir: str | None, session_id: str, as_json: bool = False) -> None:
    """Automatically calibrate all uncalibrated experiences from a session."""
    store = _get_store(data_dir)
    memory = RoleMemory()  # Shared cross-project growth DB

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
        console.print(f"[yellow]Auto-calibration failed: {e}[/yellow]")
        return

    if as_json:
        console.print(json.dumps(result, indent=2, ensure_ascii=False))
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

    console.print(f"\n[green]Calibrated {len(calibrated)}/{len(result.get('calibrations', []))} experiences.[/green]")


def _run_auto_evolve(data_dir: str | None, as_json: bool, dry_run: bool = True) -> None:
    """Check all roles for evolution eligibility and evolve those that qualify.

    dry_run=True (default): only reports suggestions, does not write to roles.py.
    dry_run=False: applies suggestions to roles.py. Requires explicit opt-in.
    """
    store = _get_store(data_dir)
    memory = RoleMemory()  # Use shared cross-project growth DB
    engine = _make_engine(data_dir)[0]

    if not as_json:
        mode = "[cyan](dry-run)[/cyan]" if dry_run else "[yellow](writing)[/yellow]"
        console.print(f"\n[cyan]Checking which experts qualify for evolution... {mode}[/cyan]")

    stats = memory.stats()
    # Use calibrated count (by_outcome), not total count (by_role),
    # because evolve_role() requires min_calibrations calibrated experiences.
    calibrated_by_role: dict[str, int] = {}
    for role in AgentRole:
        # Count calibrated experiences for this role across all outcomes
        role_experiences = memory.load_for_role(role, limit=100)
        calibrated_count = sum(1 for e in role_experiences if e.outcome is not None)
        calibrated_by_role[role.value] = calibrated_count

    evolved_any = False

    for role in AgentRole:
        count = calibrated_by_role.get(role.value, 0)
        if count < 5:
            if not as_json:
                console.print(f"  [dim]{role.value}: {count}/5 calibrations (waiting)[/dim]")
            continue

        if not as_json:
            console.print(f"  [green]{role.value}: {count} calibrations — evolving[/green]")

        try:
            report = asyncio.run(engine._async_evolve_role(role, memory, min_calibrations=5))
        except Exception as e:
            console.print(f"  [yellow]{role.value}: evolution failed — {e}[/yellow]")
            continue

        if report is None:
            # Shouldn't happen since we check count >= 5 above, but handle it
            if not as_json:
                console.print(f"  [dim]{role.value}: not enough calibrated data[/dim]")
            continue

        has_suggestions = bool(report.suggested_perspective_additions or report.suggested_framework_changes)
        if not has_suggestions:
            if not as_json:
                console.print(f"  [dim]{role.value}: no suggestions this round[/dim]")
            continue

        # Apply or preview changes
        writer = EvolutionWriter(project_name=detect_project_name())
        try:
            result = writer.apply(report, dry_run=dry_run)
            applied = result.get("applied", [])
            skipped = result.get("skipped", [])
            if not as_json:
                if dry_run:
                    console.print(f"  [cyan]{role.value}: {len(applied)} suggestions (dry-run — not written)[/cyan]")
                    console.print(f"  [dim]Use 'forge-council evolve --role {role.value} --apply' to apply.[/dim]")
                else:
                    console.print(f"  [green]{role.value}: applied {len(applied)} changes to roles.py[/green]")
                for item in applied:
                    console.print(f"    {'+ ' if dry_run else '✓ '}{item}")
                if skipped:
                    console.print(f"  [dim]{role.value}: {len(skipped)} already present[/dim]")
            evolved_any = True
        except Exception as e:
            console.print(f"  [yellow]{role.value}: apply failed — {e}[/yellow]")

    if not as_json:
        if evolved_any:
            console.print("\n[green]Evolution complete. Use 'git diff forge_council/roles.py' to review.[/green]")
        else:
            console.print("\n[dim]No roles qualified for evolution this round.[/dim]")


@cli.command(name="calibrate")
@click.option("--session-id", "-s", required=True, help="Discussion session ID to calibrate.")
@click.option("--data-dir", "data_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Directory for ForgeCouncil data. Defaults to ~/.forge-council/projects/<project-name>/.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def calibrate(session_id: str, data_dir: str | None, as_json: bool):
    """Calibrate experts' judgments from a past discussion (L2)."""
    from forge_council.calibration import Calibrator, calibrate_session

    store = _get_store(data_dir)
    memory = RoleMemory()  # Shared cross-project growth DB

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

    console.print(f"[cyan]Calibrating {len(uncalibrated)} experiences from session {session_id[:8]}...[/cyan]")

    try:
        result = asyncio.run(calibrate_session(session_id, store=store, memory=memory))
    except Exception as e:
        console.print(f"[red]Calibration failed: {e}[/red]")
        sys.exit(1)

    if as_json:
        console.print(json.dumps(result, indent=2, ensure_ascii=False))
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


@cli.command(name="evolve")
@click.option("--role", "-r", type=click.Choice([r.value for r in AgentRole]),
              help="Role to analyze and evolve (omit with --all to evolve all qualifying roles).")
@click.option("--all", "evolve_all", is_flag=True,
              help="Evolve all roles with enough calibration data.")
@click.option("--min-calibrations", default=5, show_default=True,
              help="Minimum calibrated experiences needed.")
@click.option("--data-dir", "data_dir", type=click.Path(file_okay=False, dir_okay=True),
              help="Directory for ForgeCouncil data. Defaults to ~/.forge-council/projects/<project-name>/.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
@click.option("--apply", "apply_changes", is_flag=True,
              help="Apply suggestions to forge_council/roles.py (writes to source).")
@click.option("--dry-run", "dry_run", is_flag=True,
              help="Preview changes without writing.")
def evolve(role: str | None, evolve_all: bool, min_calibrations: int, data_dir: str | None,
           as_json: bool, apply_changes: bool, dry_run: bool):
    """Analyze experts' calibration history and propose improvements (L3).

    Use --role to target a specific role, or --all to evolve every role
    that has enough calibration data.
    """
    if not role and not evolve_all:
        console.print("[red]Specify --role <name> or use --all.[/red]")
        sys.exit(1)
    if role and evolve_all:
        console.print("[red]--role and --all are mutually exclusive.[/red]")
        sys.exit(1)

    engine, memory = _make_engine(data_dir)
    store = _get_store(data_dir)

    roles_to_process: list[tuple[AgentRole, str]] = []

    if evolve_all:
        stats = memory.stats()
        for r in AgentRole:
            count = stats.get("by_role", {}).get(r.value, 0)
            if count >= min_calibrations:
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
            count = memory.stats().get("by_role", {}).get(agent_role.value, 0)
            if not as_json:
                console.print(f"[yellow]Insufficient data: {count} experiences for {agent_role.value}[/yellow]")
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
        console.print(json.dumps(output, indent=2, ensure_ascii=False))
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
        console.print("[dim]Use --apply to write suggestions into forge_council/roles.py.[/dim]")
        return

    writer = EvolutionWriter()
    all_applied: list[str] = []
    all_skipped: list[str] = []

    for agent_role, report in actionable.items():
        result = writer.apply(report, dry_run=dry_run)
        all_applied.extend(result.get("applied", []))
        all_skipped.extend(result.get("skipped", []))

    if dry_run:
        console.print(f"\n[cyan]Dry run — {len(all_applied)} changes would be applied to forge_council/roles.py[/cyan]")
        for item in all_applied:
            console.print(f"  + {item}")
    else:
        console.print(f"\n[green]Applied {len(all_applied)} changes to forge_council/roles.py[/green]")
        for item in all_applied:
            console.print(f"  ✓ {item}")
        console.print("[dim]Use 'git diff forge_council/roles.py' to review changes.[/dim]")

    if all_skipped:
        console.print(f"\n[dim]{len(all_skipped)} items already present (skipped)[/dim]")


@cli.command()
@click.option("--roles", "-r", multiple=True, type=click.Choice([r.value for r in AgentRole]))
@click.option("--add", "add_role", help="Add a role to defaults.")
def config(roles: tuple[str, ...], add_role: str | None):
    """Manage council configuration."""
    from forge_council.engine import CouncilEngine
    table = Table(title="Available Council Roles")
    table.add_column("Role", style="cyan")
    table.add_column("Perspective", style="dim")
    for role in AgentRole:
        perspective = CouncilEngine.ROLE_PERSPECTIVES.get(role, "")
        table.add_row(role.value, perspective[:80] + "..." if len(perspective) > 80 else perspective)
    console.print(table)
    if add_role:
        console.print(f"\n[green]Role '{add_role}' configured.[/green]")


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
            _print_json(session)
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
        console.print(json.dumps(recent, indent=2, ensure_ascii=False))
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
        console.print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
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


def main():
    cli()


if __name__ == "__main__":
    main()
