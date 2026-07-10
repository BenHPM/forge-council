"""ForgeCouncil CLI — Multi-model council for technical decisions."""

from __future__ import annotations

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

from forge_council.config import get_defaults, get_proxy_url
from forge_council.engine import CouncilEngine, ModelTier
from forge_council.members import auto_select_roster
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, DiscussionSession
from forge_council.store import DiscussionStore

console = Console()


@click.group()
@click.version_option()
def cli():
    """ForgeCouncil — Multi-model council for technical decisions."""
    pass


# Shared store instance (uses default path)
_default_store: DiscussionStore | None = None


def _get_store() -> DiscussionStore:
    global _default_store
    if _default_store is None:
        _default_store = DiscussionStore()
    return _default_store


def _parse_roles(role_strings: tuple[str, ...]) -> list[AgentRole]:
    """Parse role strings, supporting comma-separated values.

    Raises click.BadParameter for unknown role names with available options.
    """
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


def _make_engine() -> tuple[CouncilEngine, RoleMemory]:
    """Create a CouncilEngine and RoleMemory from config (proxy_url from config/env).

    Returns:
        (engine, memory) — both share the same SQLite database.
    """
    defaults = get_defaults()
    proxy_url = get_proxy_url()
    store = _get_store()
    memory = RoleMemory(store.db_path)
    engine = CouncilEngine(proxy_url=proxy_url, memory=memory, memory_limit=defaults.get("memory_limit", 3))
    return engine, memory


# ─── Progress callback type ──────────────────────────────────────────────────
# Called as: on_progress(phase: str, detail: str)
# phase: "round_start" | "member_call" | "round_complete" | "synthesizing" | "done"
ProgressCb = Callable[[str, str], None]


def _run_discuss_with_progress(
    engine: CouncilEngine,
    session: DiscussionSession,
    rounds: int,
    on_progress: ProgressCb | None = None,
) -> tuple[DiscussionSession, bool]:
    """Run discuss() in a sync context with progress callbacks.

    Returns:
        (session, success) — success is False when the discussion failed.
    """
    success = False

    def _report(phase: str, detail: str) -> None:
        if on_progress:
            on_progress(phase, detail)

    try:
        async def _run() -> DiscussionSession:
            _report("start", f"Starting {rounds} rounds with {len(session.members)} members")

            for i in range(1, rounds + 1):
                _report("round_start", f"Round {i}/{rounds}")
                for member in session.members:
                    _report("member_call", f"{member.role.value} responding...")
                round_data = await engine._round(session, i)
                session.rounds.append(round_data)
                _report("round_complete", f"Round {i} done")

            _report("synthesizing", "Synthesizing final recommendation...")
            session.synthesis = await engine._synthesize(session)
            _report("done", "Complete")
            return session

        result = asyncio.run(_run())
        success = True
        return result, success

    except Exception as e:
        _report("error", str(e))
        return session, False


# ─── Progress display (Rich Live) ─────────────────────────────────────────────

class ProgressDisplay:
    """Rich-based live progress display for discussions."""

    def __init__(self, topic: str, members: list[AgentRole], rounds: int):
        self.topic = topic
        self.members = members
        self.total_rounds = rounds
        self._phase = "starting"
        self._detail = ""
        self.session_rounds: int = 0

    def _render(self) -> Panel:
        member_names = ", ".join(m.value for m in self.members)
        if self._phase == "member_call":
            lines = [
                Text.assemble(
                    ("Round ", "dim"),
                    (f"{len(self.session_rounds) + 1}/{self.total_rounds}", "bold yellow"),
                ),
                Text.assemble(
                    ("Querying ", "dim"),
                    (self._detail, "bold cyan"),
                ),
                Text.assemble(
                    ("Members: ", "dim"),
                    (member_names, "white"),
                ),
            ]
            spinner = Spinner("dots", style="blue")
            content = Text.assemble(
                Text("\n\n"),
                spinner,
                Text("  "),
                lines[0],
                Text("\n"),
                lines[1],
                Text("\n"),
                lines[2],
                Text("\n\n"),
            )
        elif self._phase == "synthesizing":
            content = Text.assemble(
                Text("\n\n"),
                Spinner("dots", style="green"),
                Text("  "),
                Text("Synthesizing council recommendation...", style="bold green"),
                Text("\n"),
                Text(f"Members: {member_names}", style="dim"),
                Text("\n\n"),
            )
        elif self._phase == "done":
            content = Text("\n")
        else:
            content = Text.assemble(
                Text("\n\n"),
                Text(f"Topic: {self.topic}", style="bold cyan"),
                Text(f"\nRounds: {self.total_rounds} | Members: {member_names}"),
                Text("\n\n"),
            )

        return Panel(content, title="[bold]ForgeCouncil[/bold]", border_style="blue")

    def __call__(self, phase: str, detail: str) -> None:
        self._phase = phase
        self._detail = detail
        if phase == "round_complete":
            self.session_rounds += 1


def _print_header(topic: str, members: Sequence[str], rounds: int, tier: str):
    member_count = len(members)
    console.print()
    console.print(
        Panel(
            f"[bold]Topic:[/bold] {topic}\n"
            f"[bold cyan]Experts:[/bold cyan] {member_count} — {', '.join(members)}\n"
            f"[bold]Rounds:[/bold] {rounds}  [bold]Tier:[/bold] {tier}",
            title=f"[bold]ForgeCouncil[/bold]  [dim]{member_count} experts, {rounds} rounds[/dim]",
            border_style="blue",
        )
    )
    console.print()


def _print_results(session: DiscussionSession):
    if sys.stdout.encoding and sys.stdout.encoding.upper() not in ("UTF-8", "UTF8"):
        sys.stdout.reconfigure(encoding="utf-8")

    member_count = len(session.members)
    round_count = len(session.rounds)

    # Summary banner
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
                console.print(
                    f"\n[bold red][{member.role.value}][/bold red] [dim](error)[/dim]\n"
                    f"[red]{error}[/red]"
                )
            else:
                console.print(
                    f"\n[bold cyan][{member.role.value}][/bold cyan]\n"
                    f"{response[:500]}{'...' if len(response) > 500 else ''}"
                )
        console.print()

    if session.synthesis:
        console.print("[bold green]━━━ Synthesis ━━━[/bold green]")
        console.print()
        console.print(Markdown(session.synthesis))
        console.print()
    else:
        console.print("[bold red]━━━ 无法生成综合结论（无有效响应）━━━[/bold red]")
        console.print()


def _save_report(session: DiscussionSession, path: Path):
    """Save discussion as a markdown report."""
    member_count = len(session.members)
    round_count = len(session.rounds)
    lines = [
        f"# ForgeCouncil Discussion Report",
        f"",
        f"**Topic:** {session.topic}",
        f"**Date:** {session.created_at.isoformat()}",
        f"**Mode:** {session.mode}",
        f"",
        f"> **{member_count} experts · {round_count} rounds** — {', '.join(m.role.value for m in session.members)}",
        f"",
        f"---",
        f"",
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
        "summary": {
            "experts": member_count,
            "rounds": round_count,
            "roles": [m.role.value for m in session.members],
            "description": f"{member_count} experts, {round_count} rounds",
        },
        "id": session.id,
        "topic": session.topic,
        "mode": session.mode,
        "members": [
            {
                "id": m.id,
                "role": m.role.value,
                "model": m.model.model_id,
                "perspective": m.perspective,
            }
            for m in session.members
        ],
        "rounds": [
            {
                "round": r.round_number,
                "responses": r.responses,
                "errors": r.errors,
            }
            for r in session.rounds
        ],
        "success": bool(session.synthesis),
        "synthesis": session.synthesis,
        "created_at": session.created_at.isoformat(),
    }
    console.print(json.dumps(data, indent=2, ensure_ascii=False))


# ─── CLI Commands ─────────────────────────────────────────────────────────────

@cli.command()
@click.argument("topic", required=True)
@click.option(
    "--roles",
    "-r",
    multiple=True,
    default=["SystemArchitect", "SoftwareDeveloper", "TheOpponent"],
    help="Council member roles, comma-separated (e.g. 'SystemArchitect,SoftwareDeveloper,TheOpponent').",
)
@click.option("--rounds", "-n", default=None, type=int, help="Number of discussion rounds (default from config).")
@click.option(
    "--tier",
    "-t",
    type=click.Choice(["fast", "strong"]),
    default=None,
    help="Model tier: fast (Sonnet) or strong (Opus) (default from config).",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="Save discussion to markdown file.",
)
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
@click.option("--quiet", "-q", is_flag=True, help="Minimal output (header + results only).")
@click.option("--triggered-by", hidden=True, help="Internal: who triggered this discussion (skill, relay, manual).")
def discuss(
    topic: str,
    roles: tuple[str, ...],
    rounds: int | None,
    tier: str | None,
    output: str | None,
    as_json: bool,
    quiet: bool,
    triggered_by: str | None,
):
    """Run a council discussion on TOPIC.

    Example:
        forge-council discuss "Should we split the monolith?"
        forge-council discuss "How to handle ASR failures?" -r "SystemArchitect,SecurityArchitect"
        forge-council discuss "Pick a caching strategy" -r "SoftwareDeveloper,DevOpsEngineer" -n 2
    """
    # Validate topic length
    if len(topic) > 2000:
        console.print("[red]Topic too long (max 2000 characters). Please be more concise.[/red]")
        sys.exit(1)

    if not topic.strip():
        console.print("[red]Topic cannot be empty.[/red]")
        sys.exit(1)

    defaults = get_defaults()
    rounds = rounds or defaults.get("default_rounds", 3)
    tier = tier or "fast"

    # Emit a machine-readable marker on stderr when triggered by skill/relay
    if triggered_by:
        safe = triggered_by.replace("\n", "").replace("\r", "")[:64]
        print(f"FORGE_COUNCIL_TRIGGER={safe}", file=sys.stderr, flush=True)

    raw_role_strs = list(roles)
    auto_roster = any(r.lower() == "auto" for r in raw_role_strs)

    if auto_roster:
        parsed_roles = []
        _, auto_rounds, _ = auto_select_roster(topic)
        rounds = auto_rounds
    else:
        parsed_roles = _parse_roles(raw_role_strs)
        if len(parsed_roles) > defaults.get("default_max_members", 8):
            console.print("[red]Maximum 8 roles allowed per discussion.[/red]")
            sys.exit(1)

    engine, memory = _make_engine()
    session = engine.build_session(topic, parsed_roles, default_tier=ModelTier(tier), auto_roster=auto_roster)

    # After build_session, parsed_roles may be empty if auto_roster — pull from session
    effective_roles = parsed_roles if parsed_roles else session.members

    # If auto mode, display rationale
    if auto_roster and not as_json:
        _, _, rationale = CouncilEngine.auto_select_roster(topic)
        console.print(f"[dim]Auto-selected experts: {rationale}[/dim]\n")

    if not as_json:
        role_values = [r.value for r in effective_roles]
        _print_header(topic, role_values, rounds, tier)

    # Progress display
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
        print(f"FORGE_COUNCIL_DONE=failed error={e}", file=sys.stderr, flush=True)
        sys.exit(1)

    # Emit completion marker for relay / skill consumers
    status = "success" if success else "failed"
    error_detail = ""
    if not success:
        # Check if any round had all-member failures (errors stored in round.errors dict)
        for rnd in session.rounds:
            if len(rnd.errors) == len(rnd.responses) and rnd.errors:
                error_detail = " all_members_failed"
                break
    print(f"FORGE_COUNCIL_DONE={status}{error_detail}", file=sys.stderr, flush=True)

    # Persist session to SQLite + Markdown (P0 fix: discuss was never saving)
    try:
        _get_store().save(session)
    except Exception as e:
        console.print(f"[yellow]Warning: failed to save session to database: {e}[/yellow]")

    if defaults.get("save_reports", True) and not output:
        report_dir = defaults.get("report_dir", "output/discussions")
        Path(report_dir).mkdir(parents=True, exist_ok=True)
        output = str(Path(report_dir) / f"{session.created_at.strftime('%Y%m%d')}_{session.id}.md")

    if output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        _save_report(session, Path(output))

    if as_json:
        _print_json(session)
    else:
        _print_results(session)


@cli.command(name="calibrate")
@click.option("--session-id", "-s", required=True, help="Discussion session ID to calibrate.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def calibrate(session_id: str, as_json: bool):
    """Calibrate experts' judgments from a past discussion (L2).

    Asks each expert to self-assess how their position related to the
    actual outcome. Results are stored in the experience database.
    """
    from forge_council.calibration import Calibrator, calibrate_session
    from forge_council.memory import RoleMemory

    store = _get_store()
    memory = RoleMemory(store.db_path)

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
@click.option("--role", "-r", required=True, type=click.Choice([r.value for r in AgentRole]),
              help="Role to analyze and evolve.")
@click.option("--min-calibrations", default=5, show_default=True, help="Minimum calibrated experiences needed.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def evolve(role: str, min_calibrations: int, as_json: bool):
    """Analyze an expert's calibration history and propose improvements (L3).

    Requires at least --min-calibrations calibrated experiences for the role.
    """
    from forge_council.evolution import EvolutionEngine, EvolutionReport
    from forge_council.memory import RoleMemory

    agent_role = AgentRole(role)
    store = _get_store()
    memory = RoleMemory(store.db_path)
    engine, _ = _make_engine()

    console.print(f"[cyan]Analyzing {agent_role.value}'s calibration history...[/cyan]")

    try:
        report = asyncio.run(engine._async_evolve_role(agent_role, memory, min_calibrations))
    except Exception as e:
        console.print(f"[red]Evolution analysis failed: {e}[/red]")
        sys.exit(1)

    if report is None:
        stats = memory.stats()
        role_count = stats.get("by_role", {}).get(agent_role.value, 0)
        console.print(f"[yellow]Insufficient data: {role_count} experiences for {agent_role.value} "
                       f"(need {min_calibrations} calibrated).[/yellow]")
        console.print("[dim]Run 'forge-council calibrate' first to build calibration history.[/dim]")
        sys.exit(0)

    if as_json:
        console.print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        return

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

    console.print(f"\n[green]Analysis complete.[/green] Apply perspective additions to defaults.yaml when ready.")


@cli.command()
@click.option(
    "--roles",
    "-r",
    multiple=True,
    type=click.Choice([r.value for r in AgentRole]),
)
@click.option("--add", "add_role", help="Add a role to defaults.")
def config(roles: tuple[str, ...], add_role: str | None):
    """Manage council configuration."""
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
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def history(limit: int, discussion_id: str | None, as_json: bool):
    """View saved discussion history.

    Examples:
        forge-council history              # list recent discussions
        forge-council history --id <id>    # show full discussion
        forge-council history -n 20        # show 20 recent
    """
    store = _get_store()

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
                          f"Date: {session.created_at.isoformat()}[/dim]")
            console.print()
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
    console.print(f"\n[dim]Use 'forge-council history --id <id>' to view a discussion.[/dim]")


@cli.command(name="scan")
@click.argument("project_path", type=click.Path(exists=True))
@click.option("--tool", "-t", type=click.Choice(["auto", "tach", "basic"]), default="auto",
              help="Scanner to use (default: auto-detect).")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def scan(project_path: str, tool: str, as_json: bool):
    """Scan a project for architecture health.

    Uses tach (Python) if available, otherwise falls back to basic import analysis.

    Examples:
        forge-council scan .
        forge-council scan . --tool tach
        forge-council scan . --json
    """
    from forge_council.scanner import scan_project, ScannerResult

    console.print(f"[dim]Scanning: {project_path}[/dim]")

    result: ScannerResult = scan_project(project_path, tool=tool if tool != "auto" else None)

    if as_json:
        console.print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        return

    if result.errors:
        console.print(f"[red]Errors:[/red]")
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


def main():
    cli()


if __name__ == "__main__":
    main()
