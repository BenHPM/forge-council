#!/usr/bin/env python3
"""ForgeCouncil CLI — Multi-model council for technical decisions."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import click
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from forge_council.engine import CouncilEngine
from forge_council.models import AgentRole, DiscussionSession, ModelTier

console = Console()


@click.group()
@click.version_option()
def cli():
    """ForgeCouncil — Multi-model council for technical decisions."""
    pass


def _parse_roles(role_strings: tuple[str, ...]) -> list[AgentRole]:
    """Parse role strings, supporting comma-separated values."""
    roles = []
    for rs in role_strings:
        for r in rs.split(","):
            r = r.strip()
            if r:
                roles.append(AgentRole(r))
    return roles


@cli.command()
@click.argument("topic", required=True)
@click.option(
    "--roles",
    "-r",
    multiple=True,
    default=["SystemArchitect", "SoftwareDeveloper", "TheOpponent"],
    help="Council member roles, comma-separated (e.g. 'SystemArchitect,SoftwareDeveloper,TheOpponent').",
)
@click.option("--rounds", "-n", default=3, help="Number of discussion rounds.")
@click.option(
    "--tier",
    "-t",
    type=click.Choice(["fast", "strong"]),
    default="fast",
    help="Model tier: fast (Sonnet) or strong (Opus).",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="Save discussion to markdown file.",
)
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
def discuss(
    topic: str,
    roles: tuple[str, ...],
    rounds: int,
    tier: str,
    output: str | None,
    as_json: bool,
):
    """Run a council discussion on TOPIC.

    Example:
        forge-council discuss "Should we split the monolith?"
        forge-council discuss "How to handle ASR failures?" -r "SystemArchitect,SecurityArchitect"
        forge-council discuss "Pick a caching strategy" -r "SoftwareDeveloper,DevOpsEngineer" -n 2
    """
    parsed_roles = _parse_roles(roles)
    if len(parsed_roles) > 8:
        console.print("[red]Maximum 8 roles allowed per discussion.[/red]")
        sys.exit(1)

    engine = CouncilEngine()

    role_enums = parsed_roles
    session = engine.build_session(topic, role_enums)

    if not as_json:
        _print_header(topic, [r.value for r in parsed_roles], rounds, tier)

    try:
        session = asyncio.run(engine.discuss(session, rounds=rounds))
    except Exception as e:
        console.print(f"[red]Error during discussion: {e}[/red]")
        sys.exit(1)

    if output:
        _save_report(session, Path(output))

    if as_json:
        _print_json(session)
    else:
        _print_results(session)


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


@cli.command()
@click.argument("project_path", type=click.Path(exists=True))
@click.option("--json", "as_json", is_flag=True)
def scan(project_path: str, as_json: bool):
    """Scan a project for architecture health (placeholder — tach/dc integration coming)."""
    console.print(f"[yellow]Project scanner not yet implemented.[/yellow]")
    console.print(f"Target: {project_path}")
    console.print("Coming soon: tach (Python) + dependency-cruiser (JS/TS) integration")


def _print_header(topic: str, roles: tuple[str, ...], rounds: int, tier: str):
    console.print()
    console.print(
        Panel(
            f"[bold cyan]Topic:[/bold cyan] {topic}\n"
            f"[bold]Members:[/bold] {', '.join(roles)}\n"
            f"[bold]Rounds:[/bold] {rounds} | [bold]Tier:[/bold] {tier}",
            title="[bold]ForgeCouncil[/bold]",
            border_style="blue",
        )
    )
    console.print()


def _print_results(session: DiscussionSession):
    for i, round_data in enumerate(session.rounds, 1):
        console.print(f"[bold yellow]━━━ Round {i} ━━━[/bold yellow]")
        for member in session.members:
            response = round_data.responses.get(member.id, "[no response]")
            console.print(
                f"\n[bold cyan][{member.role.value}][/bold cyan]\n"
                f"{response[:500]}{'...' if len(response) > 500 else ''}"
            )
        console.print()

    console.print("[bold green]━━━ Synthesis ━━━[/bold green]")
    console.print()
    console.print(Markdown(session.synthesis))
    console.print()


def _save_report(session: DiscussionSession, path: Path):
    """Save discussion as a markdown report."""
    lines = [
        f"# ForgeCouncil Discussion Report",
        f"",
        f"**Topic:** {session.topic}",
        f"**Date:** {session.created_at.isoformat()}",
        f"**Mode:** {session.mode}",
        f"**Members:** {', '.join(m.role.value for m in session.members)}",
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
    data: dict[str, Any] = {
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
            }
            for r in session.rounds
        ],
        "synthesis": session.synthesis,
        "created_at": session.created_at.isoformat(),
    }
    console.print(json.dumps(data, indent=2, ensure_ascii=False))


def main():
    cli()


if __name__ == "__main__":
    main()
