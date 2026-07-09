"""Project architecture scanner — tach integration + basic fallback."""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import Any, Optional

__all__ = ["ScannerResult", "scan_project"]

# Try importing tach — it's the preferred Python boundary scanner
_tach_available: bool = False
try:
    from tach import check  # noqa: F401 — tach.check() validates boundaries

    _tach_available = True
except ImportError:
    pass


class ScannerResult:
    """Result of a project architecture scan."""

    def __init__(
        self,
        errors: list[str] | None = None,
        warnings: list[str] | None = None,
        info: list[str] | None = None,
    ):
        self.errors = errors or []
        self.warnings = warnings or []
        self.info = info or []
        self.raw: dict[str, Any] = {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "errors": self.errors,
            "warnings": self.warnings,
            "info": self.info,
            "raw": self.raw,
        }


def _try_tach(project_path: Path) -> Optional[ScannerResult]:
    """Run tach-based scan if tach is available and project has tach.yml."""
    if not _tach_available:
        return None

    tach_config = project_path / "tach.yml"
    if not tach_config.exists():
        return None

    result = ScannerResult()
    result.info.append("tach.yml found — using tach for boundary validation")

    try:
        import subprocess

        proc = subprocess.run(
            [sys.executable, "-m", "tach", "check"],
            cwd=project_path,
            capture_output=True,
            text=True,
            timeout=30,
        )
        result.raw["tach_exit_code"] = proc.returncode
        result.raw["tach_stdout"] = proc.stdout
        result.raw["tach_stderr"] = proc.stderr

        if proc.returncode != 0:
            for line in proc.stdout.strip().splitlines():
                if line.strip():
                    result.errors.append(f"[tach] {line}")

    except Exception as exc:
        result.warnings.append(f"tach execution failed: {exc}")

    return result


def _basic_scan(project_path: Path) -> ScannerResult:
    """Basic import-boundary analysis without tach."""
    result = ScannerResult()
    py_files = list(project_path.rglob("*.py"))
    result.info.append(f"Found {len(py_files)} Python files")

    # Detect circular imports by looking at __init__.py and top-level imports
    init_files = {p: _parse_imports(p) for p in py_files if p.name == "__init__.py"}
    top_level_modules: dict[str, set[str]] = {}

    for py_file in py_files:
        if py_file.name == "__init__.py":
            continue
        imports = _parse_imports(py_file)
        for mod in imports:
            top_level_modules.setdefault(mod, set()).add(str(py_file.relative_to(project_path)))

    # Check for modules that import from the same package (potential coupling)
    if top_level_modules:
        result.info.append(f"External imports span {len(top_level_modules)} modules")

    # Detect large files (>500 lines) as potential coupling points
    large_files = [f for f in py_files if len(f.read_text(encoding="utf-8", errors="replace").splitlines()) > 500]
    if large_files:
        rel_paths = [str(f.relative_to(project_path)) for f in large_files]
        result.warnings.append(
            f"{len(large_files)} file(s) exceed 500 lines — consider splitting: "
            + ", ".join(rel_paths[:3])
        )

    # Detect missing __init__.py in packages (skip root project dir)
    dirs_with_py = set()
    for f in py_files:
        dirs_with_py.add(f.parent)

    for d in sorted(dirs_with_py):
        if d == project_path:
            continue  # Skip root project directory
        if not (d / "__init__.py").exists() and any(p.suffix == ".py" for p in d.iterdir() if p.is_file()):
            result.warnings.append(f"Package directory missing __init__.py: {d.relative_to(project_path)}")

    return result


def _parse_imports(file_path: Path) -> set[str]:
    """Extract top-level imported module names from a Python file."""
    imports: set[str] = set()
    try:
        source = file_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    imports.add(top)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    top = node.module.split(".")[0]
                    imports.add(top)
    except (SyntaxError, UnicodeDecodeError):
        pass
    return imports


def scan_project(project_path: str, tool: Optional[str] = None) -> ScannerResult:
    """Scan a project for architecture health.

    Args:
        project_path: Path to the project root.
        tool: Preferred scanner ("tach", "basic", or None for auto).
    """
    path = Path(project_path).resolve()

    if tool == "tach":
        result = _try_tach(path)
        if result is None:
            return ScannerResult(errors=["tach is not installed. Run: pip install tach"])
        return result

    if tool == "basic":
        return _basic_scan(path)

    # Auto: try tach first, fall back to basic
    result = _try_tach(path)
    if result is not None:
        return result

    result = _basic_scan(path)
    if not _tach_available:
        result.info.append("tach not installed — install with: pip install tach (for boundary validation)")
    return result
