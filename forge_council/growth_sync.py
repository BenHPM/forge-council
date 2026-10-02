"""Growth baseline sync — publish accumulated expert growth as a text baseline.

Two kinds of growth accumulate in ``~/.forge-council/growth/``:

``experiences.db``    L1 — per-role experiences, cross-project
``role_overrides.yaml``  L3 — evolved role perspectives and prompt frameworks

Neither can travel through git as-is.  The DB is binary, so two machines that
evolved in parallel have no merge — git can only pick one side.  The overrides
file *could* travel as text, but a plain copy has the same one-sided problem.

So this module keeps a **text baseline** in the repo::

    growth/role_overrides.yaml   same schema as the live file, directly loadable
    growth/experiences.jsonl     one JSON object per line, sorted by id

Both merge as a **union**, because both only ever accumulate:

``experiences``
    Keyed on ``id``, which is a uuid4-derived primary key and never reused, so
    a union cannot collide.  A local row wins over a baseline row with the same
    id, except that baseline calibration fills in a local row that has none.

``ROLE_PERSPECTIVES`` / ``ROLE_PROMPTS``
    ``EvolutionWriter`` only ever *appends*: a perspective addition is joined
    with a single space and forced to end in a period (``_apply_perspective_
    additions``), a framework change is inserted before the ``{perspective}``
    placeholder followed by a blank line (``_apply_framework_changes``).  Both
    sides are therefore "the packaged baseline plus appended text", and a union
    needs no knowledge of where one addition ends and the next begins: if one
    side's appended text already occurs verbatim in the other's, that side adds
    nothing and the longer value wins; otherwise the two remainders are
    concatenated — which is exactly what the writer would have produced had it
    applied both sets of additions in turn.

    Concatenating rather than splicing at the longest common prefix is
    deliberate.  A prefix splice emits the shared opening words once and glues
    the differing tails onto them ("Add a required column X. Y."), quietly
    rewriting two additions into one run-on.  Concatenation can repeat a shared
    opening phrase, but each addition stays the sentence its author wrote —
    duplication is cosmetic, a dropped or mangled addition is not.

:func:`merge_evolved` returning ``ok=False`` means a value is not "baseline
plus appended text" (hand-edited, or produced by a future writer).  Nothing is
guessed in that case: the role is reported as a conflict and the left side is
kept, because choosing silently would drop the other side's evolution.

The net effect is that ``git pull`` on a new machine *upgrades* the council
rather than merely restoring it, and ``git log growth/`` shows what each
generation of evolution added.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import yaml

BASELINE_OVERRIDES = "role_overrides.yaml"
BASELINE_EXPERIENCES = "experiences.jsonl"

_PERSPECTIVES = "ROLE_PERSPECTIVES"
_PROMPTS = "ROLE_PROMPTS"
_PLACEHOLDER = "{perspective}"

# Shortest remaining text that may be treated as "already present" rather than
# appended again. An evolution addition is a sentence; anything shorter is more
# likely a coincidental substring than a whole addition, and the safe failure
# direction is duplication.
_MIN_SHARED = 12

__all__ = [
    "BASELINE_EXPERIENCES",
    "BASELINE_OVERRIDES",
    "SyncReport",
    "default_baseline_dir",
    "export_experiences",
    "export_overrides",
    "import_experiences",
    "import_overrides",
    "merge_evolved",
    "merge_overrides",
    "read_baseline_experiences",
]


# ─── Baseline location ─────────────────────────────────────────────────────────


def default_baseline_dir() -> Path:
    """The repo's ``growth/`` directory, derived from the package location.

    Works because the package is normally installed editable from the repo
    (``pip install -e .``), so ``__file__`` sits inside it.  Falls back to
    ``./growth`` when the package is not next to a repo checkout — a wheel
    install has no repo to publish into, and the caller should pass an
    explicit directory in that case.
    """
    repo_root = Path(__file__).resolve().parent.parent
    if (repo_root / "pyproject.toml").is_file():
        return repo_root / "growth"
    return Path.cwd() / "growth"


# ─── Role override union ───────────────────────────────────────────────────────


def _load_packaged_roles() -> dict[str, dict[str, str]]:
    from forge_council.roles import _ROLES_DATA_FILE

    return yaml.safe_load(Path(_ROLES_DATA_FILE).read_text(encoding="utf-8")) or {}


def _contains(haystack: str, needle: str) -> bool:
    """Does ``haystack`` already carry the text ``needle`` adds?

    Case-sensitive, and only for a reasonably long needle: a real addition is a
    sentence, so a shorter match is as likely to be coincidence as containment.
    Below the threshold the caller concatenates instead — which repeats text at
    worst, where a wrong "already there" would drop an evolution outright.
    """
    text = needle.strip()
    return len(text) >= _MIN_SHARED and text in haystack


def _union_append_only(
    left: str, right: str, baseline: str, separator: str = " ",
) -> tuple[str, bool]:
    """Union two values that are ``baseline`` plus appended text.

    Returns ``(merged, ok)``.  ``ok=False`` means at least one side is not
    ``baseline`` plus appended text (hand-edited, or from a future writer);
    the caller must not merge those, only report them.

    The value is reassembled from the two remainders rather than rebuilt from
    parsed pieces, so a merge of a value with itself (the ordinary
    "local already equals the baseline" case) returns it byte-for-byte.  That
    matters: the caller compares the merge against the live file to decide
    whether to rewrite it, and a merge that always differs would rewrite — and
    back up — on every no-op sync.
    """
    if not baseline or not left.startswith(baseline) or not right.startswith(baseline):
        return left, False

    left_rest = left[len(baseline):]
    right_rest = right[len(baseline):]

    if left_rest == right_rest:
        return left, True
    if not right_rest or _contains(left_rest, right_rest):
        return left, True
    if not left_rest or _contains(right_rest, left_rest):
        return right, True

    # Divergent additions. Concatenation also makes the merge idempotent: the
    # merged value contains both remainders, so re-merging it with either side
    # takes one of the two branches above and returns it unchanged.
    joined = left_rest + right_rest
    if not left_rest[-1].isspace() and not right_rest[0].isspace():
        joined = left_rest + separator + right_rest
    return baseline + joined, True


def merge_evolved(
    left: str, right: str, baseline: str, section: str,
) -> tuple[str, bool]:
    """Union two evolved values for one role, section-aware."""
    if left == right:
        return left, True

    if section == _PERSPECTIVES:
        return _union_append_only(left, right, baseline)

    if section == _PROMPTS:
        # Framework changes are inserted before the placeholder, each followed
        # by a blank line, so the head is the append-only part.  The tail after
        # the placeholder is the role's task description; evolution never
        # touches it, and a difference there means this value did not come
        # from the writer.
        if _PLACEHOLDER not in left or _PLACEHOLDER not in right or _PLACEHOLDER not in baseline:
            return left, False
        base_head, base_tail = baseline.split(_PLACEHOLDER, 1)
        left_head, left_tail = left.split(_PLACEHOLDER, 1)
        right_head, right_tail = right.split(_PLACEHOLDER, 1)
        if left_tail != base_tail or right_tail != base_tail:
            return left, False
        merged_head, ok = _union_append_only(left_head, right_head, base_head, separator="\n\n")
        if not ok:
            return left, False
        return merged_head + _PLACEHOLDER + base_tail, True

    return left, False


def _merge_section(
    left: dict[str, str],
    right: dict[str, str],
    baseline: dict[str, str],
    section: str,
) -> tuple[dict[str, str], list[str]]:
    """Union two override files for one section. Returns (merged, conflicts)."""
    merged: dict[str, str] = {}
    conflicts: list[str] = []

    for role in sorted(set(left) | set(right)):
        lv, rv = left.get(role), right.get(role)
        if lv is None:
            merged[role] = rv  # type: ignore[assignment]
            continue
        if rv is None or lv == rv:
            merged[role] = lv
            continue

        merged_value, ok = merge_evolved(lv, rv, baseline.get(role, ""), section)
        if not ok:
            # Unmergeable shape. Keeping one side loses the other, so surface
            # it instead of choosing silently.
            merged[role] = lv
            conflicts.append(f"{section}.{role}")
            continue
        merged[role] = merged_value

    return merged, conflicts


def merge_overrides(left: dict, right: dict) -> tuple[dict, list[str]]:
    """Union two parsed override documents (live file vs repo baseline).

    The result keeps every key either side had.  Top-level keys other than the
    two role sections — ``REVIEW_DIMENSIONS`` is a real one, read by
    ``roles.py`` from this file — are unioned rather than passed over: an
    import that dropped a key it did not recognise would delete a locally
    registered dimension, and an export would silently stop publishing it.
    """
    packaged = _load_packaged_roles()
    merged: dict[str, Any] = {}
    conflicts: list[str] = []

    for section in (_PERSPECTIVES, _PROMPTS):
        section_merged, section_conflicts = _merge_section(
            left.get(section) or {},
            right.get(section) or {},
            packaged.get(section) or {},
            section,
        )
        # Emit an empty section only if the left document already had one, so a
        # no-op merge compares equal to ``left`` and does not rewrite the file.
        if section_merged or section in left:
            merged[section] = section_merged
        conflicts.extend(section_conflicts)

    for key in set(left) | set(right):
        if key in (_PERSPECTIVES, _PROMPTS):
            continue
        lv, rv = left.get(key), right.get(key)
        if lv is None:
            merged[key] = rv
        elif rv is None or lv == rv:
            merged[key] = lv
        elif isinstance(lv, dict) and isinstance(rv, dict):
            merged[key] = {**rv, **lv}  # local entry wins on a key collision
        else:
            merged[key] = lv
            conflicts.append(key)

    return merged, conflicts


# ─── Reports ───────────────────────────────────────────────────────────────────


@dataclass
class SyncReport:
    """What a sync actually changed. ``action`` is export/import/status."""

    action: str
    baseline_dir: Path
    # experiences
    exp_inserted: int = 0
    exp_updated: int = 0
    exp_unchanged: int = 0
    exp_only_local: int = 0
    exp_only_baseline: int = 0
    # overrides
    roles_local: list[str] = field(default_factory=list)
    roles_baseline: list[str] = field(default_factory=list)
    roles_only_local: list[str] = field(default_factory=list)
    roles_only_baseline: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    written: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "baseline_dir": str(self.baseline_dir),
            "experiences": {
                "inserted": self.exp_inserted,
                "updated": self.exp_updated,
                "unchanged": self.exp_unchanged,
                "only_local": self.exp_only_local,
                "only_baseline": self.exp_only_baseline,
            },
            "overrides": {
                "roles_local": self.roles_local,
                "roles_baseline": self.roles_baseline,
                "only_local": self.roles_only_local,
                "only_baseline": self.roles_only_baseline,
            },
            "conflicts": self.conflicts,
            "written": self.written,
        }


# ─── Experiences ───────────────────────────────────────────────────────────────

_EXPERIENCE_FIELDS = (
    "id",
    "role",
    "topic",
    "topic_category",
    "position",
    "reasoning_summary",
    "outcome",
    "outcome_notes",
    "session_id",
    "project_name",
    "created_at",
    "calibrated_at",
)


def read_baseline_experiences(path: Path) -> dict[str, dict]:
    """Read the JSONL baseline into ``{id: record}``.

    Malformed lines are skipped rather than fatal: a partially hand-edited
    baseline should degrade to "fewer records merged", not to a traceback in
    the middle of a restore.
    """
    records: dict[str, dict] = {}
    if not path.is_file():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict) and record.get("id"):
            records[record["id"]] = record
    return records


def write_baseline_experiences(path: Path, records: Iterable[dict]) -> int:
    """Write records as JSONL sorted by id.

    Sorted by id rather than ``created_at``: ids are random, so the order is
    stable across exports, which keeps ``git diff`` to the records that
    actually changed.  One record per line means one changed experience is one
    changed line, which is also what makes parallel branches merge.
    """
    ordered = sorted(records, key=lambda r: r.get("id", ""))
    lines = [
        json.dumps({k: r.get(k) for k in _EXPERIENCE_FIELDS if k in r}, ensure_ascii=False)
        for r in ordered
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    # Explicit LF: the baseline is a git-tracked text file, and write_text's default
    # platform newline turned every export on Windows into a whole-file CRLF diff
    # that git normalised straight back - noise in the review of every export.
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8", newline="\n")
    return len(lines)


def export_experiences(memory, baseline_path: Path, *, prune: bool = False) -> SyncReport:
    """Publish local experiences into the baseline.

    Default is a union: baseline rows the local DB does not have are kept, so
    a machine that has not imported yet cannot drop another machine's work.
    ``prune=True`` mirrors local exactly, which is how a deliberate deletion
    (an orphan cleanup, say) propagates.
    """
    report = SyncReport(action="export", baseline_dir=baseline_path.parent)
    local = {r["id"]: r for r in memory.all_records()}
    baseline = read_baseline_experiences(baseline_path)

    report.exp_only_local = len(set(local) - set(baseline))
    report.exp_only_baseline = len(set(baseline) - set(local))

    merged = dict(local)
    if not prune:
        for rid, record in baseline.items():
            merged.setdefault(rid, record)

    report.exp_unchanged = len(merged) - report.exp_only_local
    report.written.append(str(baseline_path))
    write_baseline_experiences(baseline_path, merged.values())
    return report


def import_experiences(memory, baseline_path: Path) -> SyncReport:
    """Merge the baseline into the local database."""
    report = SyncReport(action="import", baseline_dir=baseline_path.parent)
    baseline = read_baseline_experiences(baseline_path)
    if not baseline:
        return report

    result = memory.import_records(baseline.values())
    report.exp_inserted = result["inserted"]
    report.exp_updated = result["updated"]
    report.exp_unchanged = result["skipped"]
    report.exp_only_baseline = len(baseline)
    return report


# ─── Role overrides ────────────────────────────────────────────────────────────


def _read_yaml(path: Path) -> dict:
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def read_overrides(path: Path) -> dict:
    """Read a parsed override document; a missing file reads as empty."""
    return _read_yaml(path)


def _write_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.dump(data, default_flow_style=False, allow_unicode=True, sort_keys=True),
        encoding="utf-8",
        newline="\n",
    )


def _override_roles(document: dict) -> list[str]:
    return sorted((document.get(_PERSPECTIVES) or {}).keys())


def export_overrides(live_path: Path, baseline_path: Path) -> SyncReport:
    """Publish local overrides into the baseline as a union."""
    report = SyncReport(action="export", baseline_dir=baseline_path.parent)
    live = _read_yaml(live_path)
    baseline = _read_yaml(baseline_path)

    report.roles_local = _override_roles(live)
    report.roles_baseline = _override_roles(baseline)
    report.roles_only_local = sorted(set(report.roles_local) - set(report.roles_baseline))
    report.roles_only_baseline = sorted(set(report.roles_baseline) - set(report.roles_local))

    merged, conflicts = merge_overrides(live, baseline)
    report.conflicts = conflicts
    _write_yaml(baseline_path, merged)
    report.written.append(str(baseline_path))
    return report


def import_overrides(baseline_path: Path, live_path: Path) -> SyncReport:
    """Merge the baseline into the local overrides file.

    Writes the union, so a local evolution is never lost to a pulled baseline.
    The caller is responsible for backing up ``live_path`` first.
    """
    report = SyncReport(action="import", baseline_dir=baseline_path.parent)
    baseline = _read_yaml(baseline_path)
    if not baseline:
        return report
    live = _read_yaml(live_path)

    report.roles_local = _override_roles(live)
    report.roles_baseline = _override_roles(baseline)
    report.roles_only_local = sorted(set(report.roles_local) - set(report.roles_baseline))
    report.roles_only_baseline = sorted(set(report.roles_baseline) - set(report.roles_local))

    merged, conflicts = merge_overrides(live, baseline)
    report.conflicts = conflicts
    if merged == live:
        return report

    _write_yaml(live_path, merged)
    report.written.append(str(live_path))
    return report
