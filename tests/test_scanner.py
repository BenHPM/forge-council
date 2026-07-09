"""Tests for the project scanner module."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from forge_council.scanner import ScannerResult, _basic_scan, _parse_imports, scan_project


class TestParseImports:
    def test_simple_imports(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as fh:
            fh.write('import os\nimport sys\nfrom pathlib import Path\n')
            fh.flush()
            imports = _parse_imports(Path(fh.name))
        assert 'os' in imports
        assert 'sys' in imports
        assert 'pathlib' in imports
        assert 'Path' not in imports  # from-import only gives top-level

    def test_dotted_imports(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as fh:
            fh.write('import forge_council.engine\nfrom typing import Optional\n')
            fh.flush()
            imports = _parse_imports(Path(fh.name))
        assert 'forge_council' in imports
        assert 'typing' in imports

    def test_invalid_python_returns_empty(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as fh:
            fh.write('def broken(:\n    pass\n')
            fh.flush()
            imports = _parse_imports(Path(fh.name))
        assert imports == set()

    def test_empty_file_returns_empty(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as fh:
            fh.write('')
            fh.flush()
            imports = _parse_imports(Path(fh.name))
        assert imports == set()


class TestBasicScan:
    def test_empty_directory(self, tmp_path):
        result = _basic_scan(tmp_path)
        assert result.errors == []
        assert len(result.info) > 0

    def test_large_file_warning(self, tmp_path):
        large = tmp_path / 'big.py'
        large.write_text('\n'.join([f'x = {i}' for i in range(501)]), encoding='utf-8')
        result = _basic_scan(tmp_path)
        assert any('500 lines' in w for w in result.warnings)

    def test_missing_init_warning(self, tmp_path):
        pkg = tmp_path / 'mypackage'
        pkg.mkdir()
        (pkg / 'module.py').write_text('x = 1\n', encoding='utf-8')
        result = _basic_scan(tmp_path)
        assert any('__init__.py' in w for w in result.warnings)

    def test_package_with_init_clean(self, tmp_path):
        pkg = tmp_path / 'mypackage'
        pkg.mkdir()
        (pkg / '__init__.py').write_text('x = 1\n', encoding='utf-8')
        (pkg / 'module.py').write_text('x = 2\n', encoding='utf-8')
        result = _basic_scan(tmp_path)
        assert not any('__init__.py' in w for w in result.warnings)

    def test_no_large_file_warning_for_small(self, tmp_path):
        small = tmp_path / 'small.py'
        small.write_text('x = 1\n' * 10, encoding='utf-8')
        result = _basic_scan(tmp_path)
        assert not any('500 lines' in w for w in result.warnings)


class TestScanProject:
    def test_auto_mode_works(self, tmp_path):
        (tmp_path / 'hello.py').write_text('import os\n', encoding='utf-8')
        result = scan_project(str(tmp_path))
        assert isinstance(result, ScannerResult)

    def test_basic_mode(self, tmp_path):
        (tmp_path / 'hello.py').write_text('import os\n', encoding='utf-8')
        result = scan_project(str(tmp_path), tool='basic')
        assert isinstance(result, ScannerResult)
        assert result.errors == []

    def test_tach_mode_not_installed(self, tmp_path):
        result = scan_project(str(tmp_path), tool='tach')
        assert len(result.errors) > 0

    def test_scanner_result_serializable(self):
        r = ScannerResult()
        r.errors.append('e1')
        r.warnings.append('w1')
        r.info.append('i1')
        d = r.to_dict()
        # Should be JSON-serializable without error
        json.dumps(d)

    def test_scanner_result_empty(self):
        r = ScannerResult()
        assert r.errors == []
        assert r.warnings == []
        assert r.info == []
