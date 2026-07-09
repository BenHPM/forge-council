#!/usr/bin/env python3
"""Quick test: run a 3-round council discussion with 3 members."""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from forge_council.engine import CouncilEngine
from forge_council.models import AgentRole, ModelTier


async def main():
    engine = CouncilEngine()

    # Small council for quick test
    roles = [
        AgentRole.ARCHITECT,
        AgentRole.DEVELOPER,
        AgentRole.REVIEWER,
    ]
    session = engine.build_session(
        topic="Should a Python project use dependency injection frameworks like dependency-injector, or prefer plain constructor injection?",
        roles=roles,
    )

    print(f"\n{'='*60}")
    print(f"  ForgeCouncil Test — 3 models, 3 rounds")
    print(f"  Topic: {session.topic[:80]}...")
    print(f"  Members: {', '.join(r.value for r in roles)}")
    print(f"{'='*60}\n")

    try:
        session = await engine.discuss(session, rounds=3)
    except Exception as e:
        print(f"\n[ERROR] {e}")
        return

    # Print results
    for i, round_data in enumerate(session.rounds, 1):
        print(f"\n{'─'*50}")
        print(f"  Round {i}")
        print(f"{'─'*50}")
        for member in session.members:
            response = round_data.responses.get(member.id, "[no response]")
            print(f"\n  [{member.role.value}] ({member.model.model_id}):")
            print(f"  {response[:300]}{'...' if len(response) > 300 else ''}")

    print(f"\n{'─'*50}")
    print(f"  Synthesis")
    print(f"{'─'*50}")
    print(f"\n{session.synthesis[:800]}{'...' if len(session.synthesis) > 800 else ''}")

    # Save
    out_dir = Path(__file__).parent.parent / "output" / "discussions"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"test-{session.id}.md"
    out_file.write_text(f"# {session.topic}\n\n{session.synthesis}", encoding="utf-8")
    print(f"\n[OK] Saved to {out_file}")


if __name__ == "__main__":
    asyncio.run(main())
