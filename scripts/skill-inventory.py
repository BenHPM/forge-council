#!/usr/bin/env python3
"""List the skills in a skills directory, with the facts needed to decide about them.

Run against either side:

    python scripts/skill-inventory.py                          # ~/.claude/skills
    python scripts/skill-inventory.py --root migration/claude-home/skills
    python scripts/skill-inventory.py --root <dir> --csv       # for a spreadsheet

Why this exists (2026-10-03): the migration payload carries ~53 third-party skills
(8.9 MB) and exactly one of them records where it came from. "Can this be
reinstalled, or is the payload the only copy?" had no answer that did not depend on
somebody's memory, and the machine's own rule is now "install what is useful, not
what is plentiful" - which needs a register to decide from.

What it reports per skill: name, files, size, newest file (when it last changed),
whether it is a junction into another repo, whether an instruction file depends on
it (see scripts/lib/payload-common.ps1 for the essential list), the declared name in
SKILL.md, any provenance the skill states about itself, and the first line of its
description.

Categories are a human judgement recorded here, not a field in the files: "lark" is
the Feishu/Lark family, "doc" is the document skills, "flow" is the development
workflow family that ships together, "own" looks self-authored (Chinese prose and no
upstream README), "other" is everything else third-party.
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
from pathlib import Path

ESSENTIAL = {"vision"}

CATEGORY = {
    "doc": ("docx", "xlsx", "pptx", "pdf"),
    "flow": (
        "brainstorming", "dispatching-parallel-agents", "executing-plans", "feature-dev",
        "finishing-a-development-branch", "frontend-design", "receiving-code-review",
        "requesting-code-review", "skill-creator", "subagent-driven-development",
        "systematic-debugging", "test-driven-development", "using-git-worktrees",
        "using-superpowers", "verification-before-completion", "writing-plans",
        "writing-skills",
    ),
    "own": ("rag-skill", "verify", "vision"),
}


def category(name: str) -> str:
    if name.startswith("lark-"):
        return "lark"
    for label, names in CATEGORY.items():
        if name in names:
            return label
    return "other"


def describe(path: Path) -> dict:
    files = [p for p in path.rglob("*") if p.is_file()]
    size = sum(p.stat().st_size for p in files)
    newest = max((p.stat().st_mtime for p in files), default=0)
    link = ""
    try:
        # lstat, not stat: stat() follows a junction and reports the target, whose
        # attributes have no reparse point - so every junction looked like a real
        # directory. os.path.islink() does not help either (it is False for junctions).
        info = os.lstat(path)
        if getattr(info, "st_file_attributes", 0) & 0x400:  # FILE_ATTRIBUTE_REPARSE_POINT
            link = "link"
    except (OSError, AttributeError):
        pass

    declared = ""
    provenance = ""
    description = ""
    skill_md = path / "SKILL.md"
    if skill_md.exists():
        head = skill_md.read_text(encoding="utf-8", errors="replace")[:1500]
        front = re.match(r"^---\n(.*?)\n---", head, re.S)
        if front:
            m = re.search(r"^name:\s*\"?([^\"\n]+)\"?\s*$", front.group(1), re.M)
            if m:
                declared = m.group(1).strip()
            m = re.search(r"^(?:source|repository|homepage|origin):\s*(.+)$", front.group(1), re.M)
            if m:
                provenance = m.group(1).strip()[:60]
            m = re.search(r"^description:\s*\"?(.+?)\"?\s*$", front.group(1), re.M)
            if m:
                description = m.group(1)[:58]
    if not provenance:
        for name in ("README.md", "README", "SOURCE", "NOTICE"):
            candidate = path / name
            if candidate.exists():
                text = candidate.read_text(encoding="utf-8", errors="replace")[:800]
                m = re.search(r"(?:来源|source)\s*[:：]\s*(\S+)", text, re.I)
                if m:
                    provenance = m.group(1)[:60]
                    break
    return {
        "name": path.name,
        "files": len(files),
        "kb": size / 1024,
        "newest": datetime.datetime.fromtimestamp(newest).strftime("%Y-%m-%d") if newest else "-",
        "kind": link or ("essential" if path.name in ESSENTIAL else "install-on-demand"),
        "category": category(path.name),
        "declared": declared,
        "provenance": provenance or "-",
        "description": description or "-",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=os.path.join(os.path.expanduser("~"), ".claude", "skills"))
    parser.add_argument("--csv", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2

    rows = [describe(d) for d in sorted(root.iterdir()) if d.is_dir()]
    if args.csv:
        print("name,files,kb,newest,kind,category,provenance")
        for r in rows:
            print(f"{r['name']},{r['files']},{r['kb']:.0f},{r['newest']},{r['kind']},{r['category']},{r['provenance']}")
        return 0

    print(f"{'skill':<34}{'files':>6}{'KB':>8}  {'changed':<11}{'kind':<18}{'cat':<7}{'source':<24}description")
    print("-" * 150)
    for r in rows:
        print(f"{r['name']:<34}{r['files']:>6}{r['kb']:>8.0f}  {r['newest']:<11}{r['kind']:<18}"
              f"{r['category']:<7}{r['provenance']:<24}{r['description']}")
    total_kb = sum(r["kb"] for r in rows)
    by_cat: dict[str, float] = {}
    for r in rows:
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + r["kb"]
    print("-" * 150)
    print(f"total {len(rows)} skill(s), {total_kb / 1024:.1f} MB   " +
          "  ".join(f"{k}={v / 1024:.1f}MB" for k, v in sorted(by_cat.items(), key=lambda kv: -kv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
