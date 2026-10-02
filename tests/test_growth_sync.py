#!/usr/bin/env python3
"""Growth baseline sync (L1 experiences + L3 overrides) — union semantics.

Two things are asserted here, and they are different claims:

* **Merge algebra.**  A union of two machines' growth must keep every addition
  from both and duplicate neither, because the baseline is published to a repo
  every machine pulls from.  A merge that drops or repeats an evolved
  perspective degrades the council silently — nothing crashes.
* **Pull is an upgrade.**  The end-to-end test walks two machines through
  export → status → import → export and checks that the second machine ends up
  holding both machines' data while its own rows are untouched.

Every path is explicit: the live side resolves under the autouse
``_isolate_data_roots`` fixture, and every CLI call passes ``--dir``.  A test
that let the default resolve would write into the repo's published
``growth/`` — the one directory that must never be touched by a test.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from forge_council import cli as cli_module
from forge_council.growth_sync import (
    BASELINE_EXPERIENCES,
    BASELINE_OVERRIDES,
    export_experiences,
    export_overrides,
    import_experiences,
    import_overrides,
    merge_evolved,
    merge_overrides,
    read_baseline_experiences,
    write_baseline_experiences,
)
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, Experience

_PKG = Path(cli_module.__file__).resolve().parent
PACKAGED_ROLES_FILE = _PKG / "roles_data.yaml"
REPO_GROWTH = _PKG.parent / "growth"
PERSPECTIVES = "ROLE_PERSPECTIVES"
PROMPTS = "ROLE_PROMPTS"
PLACEHOLDER = "{perspective}"


# ─── Helpers ───────────────────────────────────────────────────────────────────


def _packaged(section: str = PERSPECTIVES) -> dict[str, str]:
    raw = yaml.safe_load(PACKAGED_ROLES_FILE.read_text(encoding="utf-8")) or {}
    return raw.get(section) or {}


def _append(current: str, addition: str) -> str:
    """Mirror ``EvolutionWriter._apply_perspective_additions``' join rule.

    Evolution appends prose to a perspective and joins with a single space
    (unless the accumulated value already ends in one).  Reproducing the rule
    here is what makes the merge tests test the *merge*, not the test's own
    idea of how values are shaped.
    """
    if current and not current.endswith(" "):
        return current + " " + addition
    return current + addition


def _exp(
    rid: str,
    *,
    role: AgentRole = AgentRole.ARCHITECT,
    calibrated: bool = False,
    position: str = "position",
    session_id: str | None = None,
) -> Experience:
    return Experience(
        id=rid,
        role=role,
        topic=f"topic-{rid}",
        position=position,
        session_id=session_id or f"sess-{rid}",
        project_name="proj",
        created_at=datetime(2026, 1, 1, 12, 0, 0),
        outcome="confirmed" if calibrated else None,
        calibrated_at=datetime(2026, 1, 2) if calibrated else None,
    )


def _record(memory: RoleMemory, rid: str) -> dict:
    for row in memory.all_records():
        if row["id"] == rid:
            return row
    raise AssertionError(f"{rid} not in store")


def _flat(output: str) -> str:
    """Collapse Rich's console wrapping so substring checks stay stable."""
    return " ".join(output.split())


def _use_live_root(monkeypatch, path: Path) -> Path:
    """Point the live growth root at ``path`` for the rest of the test."""
    from forge_council import data_dir

    monkeypatch.setattr(data_dir, "GROWTH_DATA_ROOT", path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _live_file(tmp_path: Path) -> Path:
    """A live overrides path that cannot collide with the baseline path.

    ``BASELINE_OVERRIDES`` is itself named ``role_overrides.yaml``, so writing
    the live file at ``tmp_path`` and the baseline at ``tmp_path`` would make
    them the same file and the test would prove nothing.
    """
    live = tmp_path / "live"
    live.mkdir(parents=True, exist_ok=True)
    return live / BASELINE_OVERRIDES


# ─── Merge algebra: append-only union ──────────────────────────────────────────


def test_union_of_identical_values_is_unchanged() -> None:
    value = _append("base", "only addition")
    merged, ok = merge_evolved(value, value, "base", PERSPECTIVES)
    assert ok
    assert merged == value


def test_union_keeps_each_side_addition_exactly_once() -> None:
    """The core property: pulls from two machines must not lose either edit."""
    left = _append("base", "left learned to ask for reproduction steps")
    right = _append("base", "right learned to check the rollback path")
    merged, ok = merge_evolved(left, right, "base", PERSPECTIVES)
    assert ok
    assert "left learned to ask for reproduction steps" in merged
    assert "right learned to check the rollback path" in merged
    assert merged.count("left learned to ask for reproduction steps") == 1
    assert merged.count("right learned to check the rollback path") == 1
    assert merged.startswith("base")


def test_union_keeps_both_additions_when_they_share_an_opening() -> None:
    """A shared opening phrase must not be spliced into one run-on sentence.

    Two machines that both start "Before concluding," wrote two separate
    additions.  Splicing at the longest common prefix would emit the shared
    words once and glue the tails together, rewriting both.
    """
    left = _append("base", "Before concluding, check the retry budget")
    right = _append("base", "Before concluding, check the timeout budget")
    merged, ok = merge_evolved(left, right, "base", PERSPECTIVES)
    assert ok
    assert "Before concluding, check the retry budget" in merged
    assert "Before concluding, check the timeout budget" in merged


def test_identity_merge_is_byte_exact() -> None:
    """Merging a value with the baseline it was evolved from must be a no-op.

    This is the ordinary "local already matches the baseline" import.  If the
    merge re-joined or re-stripped the text, that import would rewrite the
    file, back it up, and report a change that did not happen.
    """
    base = "A perspective that ends with a newline\n"
    value = base + "An appended addition."
    merged, ok = merge_evolved(value, base, base, PERSPECTIVES)
    assert ok
    assert merged == value


def test_union_of_prefix_superset_does_not_duplicate() -> None:
    """One side being a prefix of the other is an ordinary case, not a conflict.

    Machine A evolves once; machine B evolves twice from the same baseline.
    The result must be B's value, not A's addition appended to B's.
    """
    left = _append("base", "first addition here")
    right = _append(left, "second addition here")
    merged, ok = merge_evolved(left, right, "base", PERSPECTIVES)
    assert ok
    assert merged == right


def test_union_is_idempotent() -> None:
    """Re-merging a merged value must not append anything again.

    The sync is a loop: import, evolve, export, another machine imports and
    exports again.  A merge that re-appended on each pass would grow a
    perspective without bound.
    """
    left = _append("base", "left learned to ask for reproduction steps")
    right = _append("base", "right learned to check the rollback path")

    once, ok = merge_evolved(left, right, "base", PERSPECTIVES)
    assert ok
    assert merge_evolved(once, right, "base", PERSPECTIVES) == (once, True)
    assert merge_evolved(once, left, "base", PERSPECTIVES) == (once, True)
    assert merge_evolved(left, once, "base", PERSPECTIVES) == (once, True)


def test_union_does_not_glue_words_together() -> None:
    """A baseline ending in a space makes the writer append without a separator.

    Concatenating two such remainders would run the last word of one addition
    into the first word of the next.
    """
    base = "A perspective that ends in a space "
    left = base + "left addition"
    right = base + "right addition"
    merged, ok = merge_evolved(left, right, base, PERSPECTIVES)
    assert ok
    assert "left addition right addition" in merged


def test_union_rejects_value_that_is_not_baseline_plus_text() -> None:
    """A hand-edited value cannot be unioned — report it, never guess.

    Choosing a side silently would drop the other side's evolution, which is
    exactly the loss the baseline exists to prevent.
    """
    merged, ok = merge_evolved("hand written, ignores the baseline", "base plus X", "base", PERSPECTIVES)
    assert not ok
    assert merged == "hand written, ignores the baseline"


def test_union_rejects_empty_baseline() -> None:
    """No packaged baseline means the shape is unknown, so nothing is merged."""
    merged, ok = merge_evolved("a", "b", "", PERSPECTIVES)
    assert not ok
    assert merged == "a"


def test_prompts_union_merges_head_and_preserves_tail() -> None:
    base = f"Framework: step one. {PLACEHOLDER} then report."
    left = "Framework: step one. Extra check A. " + PLACEHOLDER + " then report."
    right = "Framework: step one. Extra check B. " + PLACEHOLDER + " then report."
    merged, ok = merge_evolved(left, right, base, PROMPTS)
    assert ok
    assert "Extra check A" in merged and "Extra check B" in merged
    assert merged.endswith(PLACEHOLDER + " then report.")
    assert merged.count(PLACEHOLDER) == 1


def test_prompts_union_rejects_changed_tail() -> None:
    """Evolution never edits the tail; a change there means a foreign value."""
    base = f"head {PLACEHOLDER} tail"
    left = f"head A {PLACEHOLDER} tail"
    right = f"head B {PLACEHOLDER} DIFFERENT tail"
    merged, ok = merge_evolved(left, right, base, PROMPTS)
    assert not ok
    assert merged == left


def test_prompts_union_rejects_missing_placeholder() -> None:
    merged, ok = merge_evolved("head A tail", "head B {perspective} tail", "head {perspective} tail", PROMPTS)
    assert not ok
    assert merged == "head A tail"


def test_unknown_section_is_never_merged() -> None:
    merged, ok = merge_evolved("a", "b", "base", "SOMETHING_ELSE")
    assert not ok
    assert merged == "a"


# ─── Merge algebra: whole documents ────────────────────────────────────────────


def test_merge_overrides_unions_roles_from_both_sides() -> None:
    packaged = _packaged()
    roles = sorted(packaged)
    assert len(roles) >= 2, "packaged role registry too small for this test"
    role_a, role_b = roles[0], roles[1]

    left = {PERSPECTIVES: {role_a: _append(packaged[role_a], "from left")}}
    right = {PERSPECTIVES: {role_b: _append(packaged[role_b], "from right")}}
    merged, conflicts = merge_overrides(left, right)

    assert conflicts == []
    assert set(merged[PERSPECTIVES]) == {role_a, role_b}
    assert "from left" in merged[PERSPECTIVES][role_a]
    assert "from right" in merged[PERSPECTIVES][role_b]


def test_merge_overrides_reports_conflict_and_keeps_left() -> None:
    packaged = _packaged()
    role = sorted(packaged)[0]

    left = {PERSPECTIVES: {role: "rewritten by hand"}}
    right = {PERSPECTIVES: {role: _append(packaged[role], "from right")}}
    merged, conflicts = merge_overrides(left, right)

    assert conflicts == [f"{PERSPECTIVES}.{role}"]
    assert merged[PERSPECTIVES][role] == "rewritten by hand"


def test_merge_overrides_is_idempotent() -> None:
    """Re-merging a merged document must be a no-op, or every sync drifts."""
    packaged = _packaged()
    role = sorted(packaged)[0]
    left = {PERSPECTIVES: {role: _append(packaged[role], "left learned to ask for evidence")}}
    right = {PERSPECTIVES: {role: _append(packaged[role], "right learned to check rollback")}}

    once, _ = merge_overrides(left, right)
    twice, _ = merge_overrides(once, right)
    assert twice == once


def test_merge_overrides_preserves_unrecognised_top_level_keys() -> None:
    """``role_overrides.yaml`` also carries REVIEW_DIMENSIONS.

    ``roles.py`` reads dimensions from this file, so a merge that emitted only
    the two role sections would delete a locally registered dimension on the
    next import — and stop publishing it on the next export.
    """
    packaged = _packaged()
    role = sorted(packaged)[0]
    local_dim = {"local_dim": {"display_name": "Local", "description": "added here"}}
    pulled_dim = {"pulled_dim": {"display_name": "Pulled", "description": "added elsewhere"}}

    left = {PERSPECTIVES: {role: packaged[role]}, "REVIEW_DIMENSIONS": local_dim}
    right = {"REVIEW_DIMENSIONS": pulled_dim}
    merged, conflicts = merge_overrides(left, right)

    assert conflicts == []
    assert set(merged["REVIEW_DIMENSIONS"]) == {"local_dim", "pulled_dim"}


def test_merge_overrides_keeps_the_left_documents_section_shape() -> None:
    """A file that never had ROLE_PROMPTS must not gain an empty one.

    The CLI compares the merge against the live file to decide whether to
    rewrite it, so an always-different merge would rewrite — and back up —
    on every import that changed nothing.
    """
    packaged = _packaged()
    role = sorted(packaged)[0]
    left = {PERSPECTIVES: {role: _append(packaged[role], "evolved on this machine")}}

    merged, _ = merge_overrides(left, {})
    assert set(merged) == {PERSPECTIVES}
    assert merged == left

    # ...but a section the baseline actually contributes is emitted.
    merged, _ = merge_overrides({}, {PERSPECTIVES: {role: packaged[role]}})
    assert PERSPECTIVES in merged


@pytest.mark.skipif(
    not (REPO_GROWTH / BASELINE_OVERRIDES).is_file(),
    reason="repo baseline not present (installed without the repo checkout)",
)
def test_published_baseline_is_mergeable_against_packaged_roles() -> None:
    """The real published baseline must decompose against roles_data.yaml.

    This is the regression guard for the merge rule itself: if a future
    ``EvolutionWriter`` stops appending (rewrites instead, or joins with a
    different separator), the published baseline stops being "packaged +
    appended text" and every pull turns into a reported conflict.  Asserting
    the property on the real artifact catches that at the source.
    """
    published = yaml.safe_load((REPO_GROWTH / BASELINE_OVERRIDES).read_text(encoding="utf-8")) or {}

    for section in (PERSPECTIVES, PROMPTS):
        packaged = _packaged(section)
        for role, value in (published.get(section) or {}).items():
            assert role in packaged, f"{section}.{role} has no packaged baseline"
            merged, ok = merge_evolved(value, packaged[role], packaged[role], section)
            assert ok, f"{section}.{role} is not packaged-baseline-plus-appended-text"
            assert merged == value


# ─── Experiences: memory-level merge ───────────────────────────────────────────


def test_import_records_inserts_new_and_keeps_existing(tmp_path) -> None:
    memory = RoleMemory(db_path=tmp_path / "m.db")
    memory.record(_exp("local01", position="local position"), project_name="p")

    counts = memory.import_records([_exp("new0001").model_dump()])

    assert counts == {"inserted": 1, "updated": 0, "skipped": 0}
    assert _record(memory, "local01")["position"] == "local position"
    assert _record(memory, "new0001")["topic"] == "topic-new0001"


def test_import_records_fills_missing_calibration_only(tmp_path) -> None:
    memory = RoleMemory(db_path=tmp_path / "m.db")
    memory.record(_exp("exp00001"), project_name="p")

    counts = memory.import_records([_exp("exp00001", calibrated=True).model_dump()])

    assert counts == {"inserted": 0, "updated": 1, "skipped": 0}
    row = _record(memory, "exp00001")
    assert row["outcome"] == "confirmed"
    assert row["calibrated_at"]


def test_import_records_never_overwrites_local_calibration(tmp_path) -> None:
    """A local outcome is a human judgement; a baseline must not silently undo it."""
    memory = RoleMemory(db_path=tmp_path / "m.db")
    memory.record(_exp("exp00002"), project_name="p")
    memory.calibrate("exp00002", "rejected", "the local verdict")

    baseline_row = _exp("exp00002", calibrated=True).model_dump()
    baseline_row["outcome_notes"] = "the baseline verdict"
    counts = memory.import_records([baseline_row])

    assert counts == {"inserted": 0, "updated": 0, "skipped": 1}
    row = _record(memory, "exp00002")
    assert row["outcome"] == "rejected"
    assert row["outcome_notes"] == "the local verdict"


def test_import_records_skips_unknown_role_and_missing_id(tmp_path) -> None:
    """A baseline from a newer version must degrade, not crash a restore."""
    memory = RoleMemory(db_path=tmp_path / "m.db")
    records = [
        dict(_exp("good0001").model_dump()),
        dict(_exp("bad00001").model_dump(), role="RoleFromTheFuture"),
        {"role": "SystemArchitect", "topic": "no id at all"},
    ]

    counts = memory.import_records(records)

    assert counts == {"inserted": 1, "updated": 0, "skipped": 2}


def test_import_records_is_idempotent(tmp_path) -> None:
    memory = RoleMemory(db_path=tmp_path / "m.db")
    records = [_exp("idem0001").model_dump(), _exp("idem0002", calibrated=True).model_dump()]

    first = memory.import_records(records)
    second = memory.import_records(records)

    assert first["inserted"] == 2
    assert second == {"inserted": 0, "updated": 0, "skipped": 2}


# ─── Experiences: file-level export/import ─────────────────────────────────────


def test_baseline_jsonl_is_sorted_and_one_record_per_line(tmp_path) -> None:
    """Stable order keeps a diff to the lines that changed, which is what makes
    two machines' baseline edits merge in git instead of conflicting."""
    path = tmp_path / BASELINE_EXPERIENCES
    write_baseline_experiences(path, [
        {"id": "zzz", "role": "SystemArchitect", "session_id": "s", "created_at": "c"},
        {"id": "aaa", "role": "SystemArchitect", "session_id": "s", "created_at": "c"},
    ])
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert lines[0].startswith('{"id": "aaa"')

    # Re-writing the same records in a different input order is byte-identical.
    before = path.read_text(encoding="utf-8")
    write_baseline_experiences(path, list(reversed(read_baseline_experiences(path).values())))
    assert path.read_text(encoding="utf-8") == before


def test_read_baseline_experiences_tolerates_malformed_lines(tmp_path) -> None:
    path = tmp_path / BASELINE_EXPERIENCES
    path.write_text(
        '{"id": "ok000001", "role": "SystemArchitect"}\n'
        "not json at all\n"
        "\n"
        '{"role": "SystemArchitect"}\n',
        encoding="utf-8",
    )
    assert list(read_baseline_experiences(path)) == ["ok000001"]


def test_export_defaults_to_union_and_prune_mirrors_local(tmp_path) -> None:
    """Union is the default so a machine that has not imported yet cannot drop
    another machine's published work.  ``--prune`` is the deliberate opposite:
    it is how an orphan cleanup propagates."""
    baseline_path = tmp_path / BASELINE_EXPERIENCES
    write_baseline_experiences(baseline_path, [
        {"id": "frombase", "role": "SystemArchitect", "session_id": "s", "created_at": "c"},
    ])
    memory = RoleMemory(db_path=tmp_path / "m.db")
    memory.record(_exp("fromlocal"), project_name="p")

    union = export_experiences(memory, baseline_path)
    assert union.exp_only_local == 1
    assert union.exp_only_baseline == 1
    assert set(read_baseline_experiences(baseline_path)) == {"fromlocal", "frombase"}

    pruned = export_experiences(memory, baseline_path, prune=True)
    assert pruned.exp_only_baseline == 1
    assert set(read_baseline_experiences(baseline_path)) == {"fromlocal"}


def test_export_import_roundtrip_preserves_every_record(tmp_path) -> None:
    src = RoleMemory(db_path=tmp_path / "src.db")
    src.record(_exp("round001", calibrated=True), project_name="p")
    src.record(_exp("round002", role=AgentRole.SECURITY), project_name="p")
    baseline_path = tmp_path / BASELINE_EXPERIENCES
    export_experiences(src, baseline_path)

    dst = RoleMemory(db_path=tmp_path / "dst.db")
    report = import_experiences(dst, baseline_path)

    assert report.exp_inserted == 2
    assert {r["id"] for r in dst.all_records()} == {"round001", "round002"}
    assert _record(dst, "round001")["outcome"] == "confirmed"
    assert _record(src, "round002")["role"] == AgentRole.SECURITY.value


def test_import_experiences_with_no_baseline_is_a_noop(tmp_path) -> None:
    memory = RoleMemory(db_path=tmp_path / "m.db")
    report = import_experiences(memory, tmp_path / "missing.jsonl")
    assert report.exp_inserted == 0
    assert memory.all_records() == []


# ─── Role overrides: file-level export/import ──────────────────────────────────


def test_overrides_export_import_roundtrip_and_no_junk_backup(tmp_path) -> None:
    packaged = _packaged()
    role = sorted(packaged)[0]
    live = _live_file(tmp_path)
    baseline = tmp_path / BASELINE_OVERRIDES
    live.write_text(
        yaml.dump({PERSPECTIVES: {role: _append(packaged[role], "evolved locally")}}),
        encoding="utf-8",
    )

    export_overrides(live, baseline)
    assert role in yaml.safe_load(baseline.read_text(encoding="utf-8"))[PERSPECTIVES]

    fresh = tmp_path / "machine-b.yaml"
    report = import_overrides(baseline, fresh)
    assert report.roles_only_baseline == [role]
    assert "evolved locally" in yaml.safe_load(fresh.read_text(encoding="utf-8"))[PERSPECTIVES][role]


def test_import_overrides_reports_no_write_when_nothing_changes(tmp_path) -> None:
    """A no-op import must not rewrite the file or leave a backup behind.

    The CLI backs up only when the merge differs from the live document; a
    backup directory filling with identical copies makes the real ones
    unidentifiable.
    """
    packaged = _packaged()
    role = sorted(packaged)[0]
    live = _live_file(tmp_path)
    doc = {PERSPECTIVES: {role: _append(packaged[role], "already here")}}
    live.write_text(yaml.dump(doc), encoding="utf-8")
    baseline = tmp_path / BASELINE_OVERRIDES
    baseline.write_text(yaml.dump(doc), encoding="utf-8")
    before = live.read_text(encoding="utf-8")

    report = import_overrides(baseline, live)

    assert report.written == []
    assert report.conflicts == []
    assert live.read_text(encoding="utf-8") == before


def test_import_overrides_never_drops_local_evolution(tmp_path) -> None:
    """The pull must be additive: local evolution survives a baseline pull."""
    packaged = _packaged()
    roles = sorted(packaged)
    role_a, role_b = roles[0], roles[1]
    live = _live_file(tmp_path)
    live.write_text(
        yaml.dump({PERSPECTIVES: {role_a: _append(packaged[role_a], "local insight")}}),
        encoding="utf-8",
    )
    baseline = tmp_path / BASELINE_OVERRIDES
    baseline.write_text(
        yaml.dump({PERSPECTIVES: {
            role_a: _append(packaged[role_a], "pulled insight"),
            role_b: _append(packaged[role_b], "pulled insight"),
        }}),
        encoding="utf-8",
    )

    report = import_overrides(baseline, live)

    merged = yaml.safe_load(live.read_text(encoding="utf-8"))[PERSPECTIVES]
    assert report.roles_only_baseline == [role_b]
    assert "local insight" in merged[role_a]
    assert "pulled insight" in merged[role_a]
    assert role_b in merged


# ─── End to end: git pull is an upgrade ────────────────────────────────────────


def test_pull_is_an_upgrade_end_to_end(tmp_path, monkeypatch) -> None:
    """Machine A publishes, machine B pulls, both keep everything.

    Walks the real CLI: export → status → import → export.  This is the whole
    point of the baseline — a new machine that only clones and imports ends up
    with the accumulated growth of every machine that published, and its own
    local rows are byte-identical afterwards.
    """
    packaged = _packaged()
    roles = sorted(packaged)
    role_a, role_b = roles[0], roles[1]
    baseline = tmp_path / "growth"
    root_a = tmp_path / "machine-a"
    root_b = tmp_path / "machine-b"
    runner = CliRunner()
    args = ["--dir", str(baseline)]

    # -- machine A: one experience, one evolved role -------------------------
    _use_live_root(monkeypatch, root_a)
    mem_a = RoleMemory()
    mem_a.record(_exp("aaaa0001", calibrated=True), project_name="proj")
    (root_a / BASELINE_OVERRIDES).write_text(
        yaml.dump({PERSPECTIVES: {role_a: _append(packaged[role_a], "A learned this")}}),
        encoding="utf-8",
    )
    result = runner.invoke(cli_module.cli, ["growth-export", *args])
    assert result.exit_code == 0, result.output
    assert "1 new" in _flat(result.output)

    # -- machine B: its own experience and its own evolved role --------------
    _use_live_root(monkeypatch, root_b)
    mem_b = RoleMemory()
    mem_b.record(_exp("bbbb0001", position="B's own position"), project_name="proj")
    (root_b / BASELINE_OVERRIDES).write_text(
        yaml.dump({PERSPECTIVES: {role_b: _append(packaged[role_b], "B learned that")}}),
        encoding="utf-8",
    )
    b_before = _record(mem_b, "bbbb0001")

    # -- status: the pull is visibly an upgrade ------------------------------
    result = runner.invoke(cli_module.cli, ["growth-status", *args])
    assert result.exit_code == 0, result.output
    flat = _flat(result.output)
    assert "pull would add" in flat
    assert "Baseline has evolution this machine lacks" in flat
    assert role_a in flat
    assert "Local has evolution the baseline lacks" in flat
    assert role_b in flat

    # -- import: both experiences, both roles, local rows untouched ----------
    result = runner.invoke(cli_module.cli, ["growth-import", *args])
    assert result.exit_code == 0, result.output
    flat = _flat(result.output)
    assert "1 new, 0 newly calibrated, 0 already present" in flat

    assert {r["id"] for r in mem_b.all_records()} == {"aaaa0001", "bbbb0001"}
    assert _record(mem_b, "aaaa0001")["outcome"] == "confirmed"
    assert _record(mem_b, "bbbb0001") == b_before

    merged_b = yaml.safe_load((root_b / BASELINE_OVERRIDES).read_text(encoding="utf-8"))[PERSPECTIVES]
    assert "A learned this" in merged_b[role_a]
    assert "B learned that" in merged_b[role_b]

    # -- B evolves role_a further, then publishes: union, not a takeover -----
    merged_b[role_a] = _append(merged_b[role_a], "B added more")
    (root_b / BASELINE_OVERRIDES).write_text(yaml.dump({PERSPECTIVES: merged_b}), encoding="utf-8")
    result = runner.invoke(cli_module.cli, ["growth-export", *args])
    assert result.exit_code == 0, result.output

    published = yaml.safe_load((baseline / BASELINE_OVERRIDES).read_text(encoding="utf-8"))[PERSPECTIVES]
    assert "A learned this" in published[role_a]
    assert "B added more" in published[role_a]
    assert "B learned that" in published[role_b]
    assert set(read_baseline_experiences(baseline / BASELINE_EXPERIENCES)) == {"aaaa0001", "bbbb0001"}

    # -- and A pulling back loses nothing ------------------------------------
    _use_live_root(monkeypatch, root_a)
    result = runner.invoke(cli_module.cli, ["growth-import", *args])
    assert result.exit_code == 0, result.output
    assert {r["id"] for r in mem_a.all_records()} == {"aaaa0001", "bbbb0001"}
    merged_a = yaml.safe_load((root_a / BASELINE_OVERRIDES).read_text(encoding="utf-8"))[PERSPECTIVES]
    assert "A learned this" in merged_a[role_a]
    assert "B added more" in merged_a[role_a]
    assert "B learned that" in merged_a[role_b]


def test_cli_import_without_baseline_is_not_an_error(tmp_path, monkeypatch) -> None:
    """A fresh clone before anyone publishes has no growth/ — a restore must
    keep going rather than fail on a missing optional directory."""
    _use_live_root(monkeypatch, tmp_path / "live")
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, ["growth-import", "--dir", str(tmp_path / "nope")])
    assert result.exit_code == 0, result.output
    assert "nothing to import" in _flat(result.output)


def test_growth_status_json_is_machine_readable(tmp_path, monkeypatch) -> None:
    """``--json`` goes to stdout as plain JSON, never through Rich.

    ``scripts/verify-deployment.ps1`` parses this output to decide whether the
    checkout's growth baseline was absorbed.  Rich wraps at the terminal width,
    so a line longer than the console — a deep baseline path, say — would come
    back split in two and stop parsing, silently downgrading the check to a
    permanent WARN.
    """
    memory = RoleMemory()
    for i in range(3):
        memory.record(_exp(f"local{i:03d}"), project_name="p")

    deep = tmp_path / ("deep-" + "d" * 40) / ("e" * 40) / ("f" * 40)
    deep.mkdir(parents=True)
    assert len(str(deep)) > 120, "path must exceed the console width to test wrapping"

    runner = CliRunner()
    result = runner.invoke(cli_module.cli, ["growth-status", "--json", "--dir", str(deep)])
    assert result.exit_code == 0, result.output

    payload = json.loads(result.output)
    assert payload["baseline_dir"] == str(deep)
    assert payload["experiences"]["local"] == 3
    assert len(payload["experiences"]["only_local"]) == 3
    assert payload["experiences"]["only_baseline"] == []


def test_cli_export_writes_a_loadable_overrides_file(tmp_path, monkeypatch) -> None:
    """The published baseline is read by ``roles.py`` directly, so it has to be
    valid role-overrides YAML — not a serialisation only this module understands."""
    from forge_council.roles import _merge_override_file

    packaged = _packaged()
    role = sorted(packaged)[0]
    live_root = _use_live_root(monkeypatch, tmp_path / "live")
    (live_root / BASELINE_OVERRIDES).write_text(
        yaml.dump({PERSPECTIVES: {role: _append(packaged[role], "published evolution")}}),
        encoding="utf-8",
    )
    baseline = tmp_path / "growth"

    runner = CliRunner()
    result = runner.invoke(cli_module.cli, ["growth-export", "--dir", str(baseline)])
    assert result.exit_code == 0, result.output

    # Load it back the way the engine does: keyed by AgentRole, through the
    # same merge helper roles.py calls at startup.
    value_to_role = {m.value: m for m in AgentRole}
    perspectives = {value_to_role[k]: v for k, v in packaged.items() if k in value_to_role}
    prompts = {value_to_role[k]: v for k, v in _packaged(PROMPTS).items() if k in value_to_role}
    merged = _merge_override_file(baseline / BASELINE_OVERRIDES, perspectives, prompts, {}, value_to_role)
    assert merged is True
    assert "published evolution" in perspectives[value_to_role[role]]


class TestBaselineLineEndings:
    """The baseline is git-tracked text; a platform newline makes every export a
    whole-file diff that git normalises back, so the review of a one-line change
    shows everything (observed on Windows exports before 2026-10-02)."""

    def test_experiences_are_written_with_lf(self, tmp_path):
        from forge_council.growth_sync import write_baseline_experiences

        path = tmp_path / "experiences.jsonl"
        write_baseline_experiences(path, [{"id": "b", "role": "SystemArchitect"},
                                         {"id": "a", "role": "QaTester"}])
        raw = path.read_bytes()
        # Written as bytes so the assertion cannot be defeated by the editor or the
        # patch tooling interpreting the escape.
        assert bytes([13, 10]) not in raw
        assert raw.decode("utf-8").splitlines() == [
            '{"id": "a", "role": "QaTester"}',
            '{"id": "b", "role": "SystemArchitect"}',
        ]

    def test_overrides_are_written_with_lf(self, tmp_path):
        from forge_council.growth_sync import export_overrides

        live = tmp_path / "role_overrides.yaml"
        live.write_text(
            "perspectives:\n  SystemArchitect: look wider\n", encoding="utf-8"
        )
        baseline = tmp_path / "published.yaml"
        export_overrides(live, baseline)
        assert bytes([13, 10]) not in baseline.read_bytes()
        assert "look wider" in baseline.read_text(encoding="utf-8")
