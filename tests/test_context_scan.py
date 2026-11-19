"""Context-scan behavior: pruning, brace patterns, and the hard budget.

These cover the 2026-11-18 regression: `--project .` on a 6.5 GB tree
re-walked the whole tree once per gatherer pattern (exclusions were applied
only after matching), so the CLI looked hung and callers killed it.  The scan
now prunes before descending and stops at a budget.
"""

from __future__ import annotations

from pathlib import Path

from forge_council import cli


class TestGlobTranslation:
    def test_double_star_matches_zero_or_more_segments(self):
        regex = cli._glob_to_regex("**/main.py")
        assert regex.match("main.py")
        assert regex.match("src/main.py")
        assert regex.match("a/b/main.py")
        assert not regex.match("main.pyc")

    def test_single_star_does_not_cross_separator(self):
        regex = cli._glob_to_regex("docs/*.md")
        assert regex.match("docs/a.md")
        assert not regex.match("docs/sub/a.md")

    def test_expand_braces(self):
        assert cli._expand_braces("**/index.{ts,js}") == ["**/index.ts", "**/index.js"]
        assert cli._expand_braces("**/app.{ts,js,py}") == [
            "**/app.ts", "**/app.js", "**/app.py",
        ]
        assert cli._expand_braces("**/main.py") == ["**/main.py"]


class TestWalkPruning:
    def test_excluded_dirs_are_not_descended(self, tmp_path: Path):
        root = tmp_path / "project"
        root.mkdir()
        (root / "main.py").write_text("# root")
        heavy = root / "knowledge-base" / "deep" / "nested"
        heavy.mkdir(parents=True)
        (heavy / "main.py").write_text("# should not be seen")

        files, stats = cli._walk_project_files(root, {"knowledge-base"}, set())

        assert files == ["main.py"]
        assert stats["dirs"] == 1  # only the root was visited
        assert stats["budget_hit"] is False

    def test_hidden_dirs_are_pruned(self, tmp_path: Path):
        root = tmp_path / "project"
        root.mkdir()
        (root / "main.py").write_text("# root")
        hidden = root / ".ralph" / "artifacts"
        hidden.mkdir(parents=True)
        (hidden / "main.py").write_text("# hidden")

        files, _ = cli._walk_project_files(root, set(), set())

        assert files == ["main.py"]

    def test_builtin_excludes_are_pruned(self, tmp_path: Path):
        root = tmp_path / "project"
        root.mkdir()
        (root / "main.py").write_text("# root")
        node_modules = root / "node_modules" / "pkg"
        node_modules.mkdir(parents=True)
        (node_modules / "index.js").write_text("// vendored")

        files, stats = cli._walk_project_files(root, set(), set())

        assert files == ["main.py"]
        assert stats["dirs"] == 1


class TestContextCollection:
    def test_brace_pattern_now_collects_typescript_entry(self, tmp_path: Path):
        root = tmp_path / "project"
        root.mkdir()
        (root / "src").mkdir()
        (root / "src" / "index.ts").write_text("// entry point")

        result = cli._collect_project_context(str(root))

        assert "// entry point" in result

    def test_large_file_is_read_capped(self, tmp_path: Path):
        root = tmp_path / "project"
        root.mkdir()
        (root / "main.py").write_text("head\n" + ("x" * 20_000) + "\nTAIL_MARKER")

        result = cli._collect_project_context(str(root))

        assert "head" in result
        assert "截断" in result
        assert "TAIL_MARKER" not in result

    def test_scan_budget_stops_and_warns(self, tmp_path: Path, monkeypatch, capsys):
        root = tmp_path / "project"
        root.mkdir()
        for i in range(8):
            d = root / f"d{i}"
            d.mkdir()
            (d / "x.py").write_text("# x")

        monkeypatch.setattr(cli, "_MAX_SCAN_DIRS", 2)
        cli._collect_project_context(str(root))

        err = capsys.readouterr().err
        assert "scan budget reached" in err
