#!/usr/bin/env python3
"""Merge one project's session archive into this machine's live store.

Called by ``scripts/restore-migration.ps1``; also usable by hand.

Why an archive and not a copied tree
    The session layer used to travel as ~250 loose files under
    ``migration/forge-council/projects/<name>/``, and restore copied them in file
    by file. That merges by *path*, which cannot tell "the source deleted this
    session" from "this machine never had it", so deletions never propagated and a
    session deleted on one machine came back on the next restore. It also made the
    payload look like source code (pytest collected 135 foreign tests out of it).

What this does instead
    Archive in, merge by *id*, and offer deletion as an explicit choice:

    * default (union): every discussion in the archive that this store does not
      have is added, with its rounds and meta-review. Nothing local is removed.
      Safe when more than one machine has been running councils.
    * ``--prune``: the archive is authoritative - local discussions it does not
      carry are deleted, along with their session Markdown and (per
      docs/data-hygiene.md R5) their experiences. Refuses to run against an empty
      archive, because "the source has nothing" and "the source was empty" must not
      look the same when the action is deletion.

Session Markdown is repaired either way: if a session exists in the live store but
its ``sessions/*.md`` is missing, the archive's copy is placed.

Exits 0 on success, 2 on an unusable archive, 3 on a refused prune.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
from pathlib import Path

DISCUSSION_COLUMNS = (
    "id", "topic", "mode", "members", "rounds_count", "synthesis", "created_at", "saved_at",
)
ROUND_COLUMNS = (
    "discussion_id", "round_number", "member_responses", "member_errors",
)
META_COLUMNS = (
    "id", "discussion_id", "covered_dimensions", "skipped_dimensions",
    "unintentional_gaps", "blind_spot_signals", "gut_feelings",
    "next_suggestions", "raw_response", "created_at",
)


def _connect_readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _discussion_ids(conn: sqlite3.Connection) -> set[str]:
    return {row[0] for row in conn.execute("select id from discussions")}


def _session_md(directory: Path, session_id: str) -> Path | None:
    """The store names a transcript ``<date>_<topic>_<id>.md``."""
    matches = sorted((directory / "sessions").glob(f"*_{session_id}.md"))
    return matches[0] if matches else None


def _copy_rows(archive: sqlite3.Connection, live: sqlite3.Connection, session_id: str) -> None:
    """Insert one discussion, its rounds and its meta-review.

    Rounds are inserted without their archive ``id`` (an AUTOINCREMENT key that
    means nothing here) so a merge can never collide with a local row; the
    discussion id is the identity that matters and it is the primary key.
    """
    row = archive.execute(
        f"select {', '.join(DISCUSSION_COLUMNS)} from discussions where id = ?", (session_id,)
    ).fetchone()
    live.execute(
        f"insert or ignore into discussions ({', '.join(DISCUSSION_COLUMNS)}) "
        f"values ({', '.join('?' * len(DISCUSSION_COLUMNS))})",
        row,
    )
    for r in archive.execute(
        f"select {', '.join(ROUND_COLUMNS)} from discussion_rounds "
        "where discussion_id = ? order by round_number",
        (session_id,),
    ):
        live.execute(
            f"insert into discussion_rounds ({', '.join(ROUND_COLUMNS)}) "
            f"values ({', '.join('?' * len(ROUND_COLUMNS))})",
            r,
        )
    for m in archive.execute(
        f"select {', '.join(META_COLUMNS)} from meta_reviews where discussion_id = ?",
        (session_id,),
    ):
        live.execute(
            f"insert or ignore into meta_reviews ({', '.join(META_COLUMNS)}) "
            f"values ({', '.join('?' * len(META_COLUMNS))})",
            m,
        )


def _delete_session(live: sqlite3.Connection, session_id: str) -> None:
    live.execute("delete from discussion_rounds where discussion_id = ?", (session_id,))
    live.execute("delete from meta_reviews where discussion_id = ?", (session_id,))
    live.execute("delete from discussions where id = ?", (session_id,))


def _prune_experiences(growth_db: Path, session_ids: set[str]) -> int:
    """R5: deleting a session must delete its experiences, or they become orphans."""
    if not growth_db or not growth_db.exists() or not session_ids:
        return 0
    conn = sqlite3.connect(growth_db)
    try:
        placeholders = ", ".join("?" * len(session_ids))
        cur = conn.execute(
            f"delete from experiences where session_id in ({placeholders})", tuple(session_ids)
        )
        conn.commit()
        return cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
    finally:
        conn.close()


def merge(
    archive_dir: Path,
    live_dir: Path,
    *,
    prune: bool = False,
    growth_db: Path | None = None,
    dry_run: bool = False,
) -> dict:
    archive_db = archive_dir / "forge_council.db"
    if not archive_db.exists():
        raise FileNotFoundError(f"archive has no forge_council.db: {archive_dir}")

    result: dict = {
        "added": [], "kept": 0, "pruned": [], "markdown_placed": 0,
        "pruned_experiences": 0, "created_store": False, "dry_run": dry_run,
    }

    archive = _connect_readonly(archive_db)
    try:
        archive_ids = _discussion_ids(archive)
        live_db = live_dir / "forge_council.db"
        live_existed = live_db.exists()

        if prune and not archive_ids:
            raise RuntimeError(
                "refusing to prune: the archive carries no sessions at all "
                "(an empty archive must not be read as 'delete everything')"
            )

        if dry_run:
            if not live_existed:
                result["added"] = sorted(archive_ids)
                result["created_store"] = True
            else:
                live = _connect_readonly(live_db)
                try:
                    live_ids = _discussion_ids(live)
                finally:
                    live.close()
                result["added"] = sorted(archive_ids - live_ids)
                result["kept"] = len(archive_ids & live_ids)
                if prune:
                    result["pruned"] = sorted(live_ids - archive_ids)
                    result["pruned_experiences"] = _count_experiences(growth_db, live_ids - archive_ids)
            result["markdown_placed"] = sum(
                1 for sid in archive_ids if _session_md(live_dir, sid) is None
            )
            return result

        live_dir.mkdir(parents=True, exist_ok=True)
        if not live_existed:
            # Nothing to merge into: the archive becomes the store, and its
            # transcripts come with it.
            #
            # Copied through SQLite's backup API rather than with a file copy: a
            # store in WAL mode keeps committed pages in <db>-wal until a
            # checkpoint, and copying the .db alone silently drops them (the
            # fixture for this very test failed that way). pack vacuums its
            # archive copies for the same reason - belt and braces, because a
            # payload missing its newest sessions is exactly the failure this
            # whole path exists to prevent.
            source = sqlite3.connect(f"file:{archive_db}?mode=ro", uri=True)
            destination = sqlite3.connect(live_db)
            try:
                source.backup(destination)
            finally:
                destination.close()
                source.close()
            result["created_store"] = True
            added = set(archive_ids)
        else:
            live = sqlite3.connect(live_db)
            try:
                live_ids = _discussion_ids(live)
                added = archive_ids - live_ids
                for sid in sorted(added):
                    _copy_rows(archive, live, sid)
                result["kept"] = len(archive_ids & live_ids)
                if prune:
                    doomed = live_ids - archive_ids
                    for sid in sorted(doomed):
                        _delete_session(live, sid)
                    result["pruned"] = sorted(doomed)
                live.commit()
            finally:
                live.close()
            if prune and result["pruned"]:
                result["pruned_experiences"] = _prune_experiences(growth_db, set(result["pruned"]))

        result["added"] = sorted(added)
        live_sessions = live_dir / "sessions"
        live_sessions.mkdir(parents=True, exist_ok=True)
        for sid in sorted(archive_ids):
            source = _session_md(archive_dir, sid)
            if source and _session_md(live_dir, sid) is None:
                shutil.copy2(source, live_sessions / source.name)
                result["markdown_placed"] += 1

        if prune:
            for sid in result["pruned"]:
                stale = _session_md(live_dir, sid)
                if stale:
                    stale.unlink()

        # Identity is this machine's: only fill in a marker that is missing here.
        archive_marker = archive_dir / ".project-marker"
        live_marker = live_dir / ".project-marker"
        if archive_marker.exists() and not live_marker.exists():
            shutil.copy2(archive_marker, live_marker)
            result["marker_placed"] = True
        return result
    finally:
        archive.close()


def _count_experiences(growth_db: Path | None, session_ids: set[str]) -> int:
    if not growth_db or not growth_db.exists() or not session_ids:
        return 0
    conn = _connect_readonly(growth_db)
    try:
        placeholders = ", ".join("?" * len(session_ids))
        return conn.execute(
            f"select count(*) from experiences where session_id in ({placeholders})",
            tuple(session_ids),
        ).fetchone()[0]
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--archive", required=True, type=Path, help="extracted archive directory")
    parser.add_argument("--live", required=True, type=Path, help="this machine's project directory")
    parser.add_argument("--prune", action="store_true",
                        help="treat the archive as authoritative and delete local sessions it lacks")
    parser.add_argument("--growth-db", type=Path, default=None,
                        help="experiences.db, so a pruned session's experiences go with it (R5)")
    parser.add_argument("--dry-run", action="store_true", help="report the plan, change nothing")
    args = parser.parse_args(argv)

    try:
        result = merge(args.archive, args.live, prune=args.prune,
                       growth_db=args.growth_db, dry_run=args.dry_run)
    except (FileNotFoundError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 3 if "refusing to prune" in str(exc) else 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
