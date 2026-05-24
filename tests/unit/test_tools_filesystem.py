"""Unit tests for twin.agent.tools_filesystem.

Covers:
- fs_read: happy path, file not found, permission error
- fs_write: creates file and parent dirs, permission error
- fs_list: lists files, glob pattern, missing dir, permission error
- _resolve_path / _validate_read_path / _validate_write_path path escaping

The tests monkey-patch the module-level WRITABLE_ROOTS and READABLE_ROOTS so
no real /twin/ paths are needed — all I/O happens inside pytest's tmp_path.
"""

from pathlib import Path

import pytest

import twin.agent.tools_filesystem as fs_module
from twin.agent.tools_filesystem import fs_list, fs_read, fs_write


@pytest.fixture(autouse=True)
def patch_fs_roots(tmp_path: Path, monkeypatch):
    """Redirect WRITABLE_ROOTS and READABLE_ROOTS to tmp_path subdirs.

    This keeps tests hermetic — no writes to the real /twin/ tree.
    """
    scratch = tmp_path / "scratch"
    docs = tmp_path / "docs"
    scratch.mkdir(parents=True)
    docs.mkdir(parents=True)

    monkeypatch.setattr(fs_module, "WRITABLE_ROOTS", [scratch])
    monkeypatch.setattr(fs_module, "READABLE_ROOTS", [scratch, docs])
    monkeypatch.setattr(fs_module, "TWIN_ROOT", tmp_path)
    monkeypatch.setattr(fs_module, "PROJECT_ROOT", tmp_path)

    return scratch, docs


# ── fs_read ──────────────────────────────────────────────────────


class TestFsRead:
    def test_reads_existing_file(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        target = scratch / "test.md"
        target.write_text("hello world", encoding="utf-8")

        result = fs_read(str(target))
        assert result == "hello world"

    def test_returns_not_found_for_missing_file(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        result = fs_read(str(scratch / "nonexistent.md"))
        assert "not found" in result.lower() or "File not found" in result

    def test_returns_permission_error_for_path_outside_allowed(self, tmp_path: Path):
        outside = tmp_path / "outside" / "secret.md"
        outside.parent.mkdir(parents=True)
        outside.write_text("secret", encoding="utf-8")

        result = fs_read(str(outside))
        assert "Access denied" in result or "outside allowed" in result

    def test_returns_error_for_directory(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        result = fs_read(str(scratch))
        assert "Not a file" in result or "not found" in result.lower()


# ── fs_write ─────────────────────────────────────────────────────


class TestFsWrite:
    def test_writes_new_file(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        target = scratch / "output.md"

        result = fs_write(str(target), "my content")
        assert "Written" in result
        assert target.read_text(encoding="utf-8") == "my content"

    def test_creates_parent_directories(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        nested = scratch / "deep" / "nested" / "file.md"

        result = fs_write(str(nested), "nested content")
        assert "Written" in result
        assert nested.exists()

    def test_overwrites_existing_file(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        target = scratch / "overwrite.md"
        target.write_text("old content", encoding="utf-8")

        fs_write(str(target), "new content")
        assert target.read_text(encoding="utf-8") == "new content"

    def test_returns_permission_error_for_path_outside_allowed(self, tmp_path: Path):
        outside = tmp_path / "docs" / "readonly.md"
        # docs is readable but not writable
        result = fs_write(str(outside), "should fail")
        assert "Access denied" in result or "outside writable" in result

    def test_reports_char_count(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        content = "a" * 42
        result = fs_write(str(scratch / "count.md"), content)
        assert "42" in result


# ── fs_list ──────────────────────────────────────────────────────


class TestFsList:
    def test_lists_files_in_directory(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        (scratch / "a.md").write_text("A", encoding="utf-8")
        (scratch / "b.txt").write_text("B", encoding="utf-8")

        result = fs_list(str(scratch))
        assert "a.md" in result
        assert "b.txt" in result

    def test_glob_pattern_filters_results(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        (scratch / "readme.md").write_text("MD", encoding="utf-8")
        (scratch / "script.py").write_text("PY", encoding="utf-8")

        result = fs_list(str(scratch), pattern="*.md")
        assert "readme.md" in result
        assert "script.py" not in result

    def test_returns_no_files_message_when_empty(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        result = fs_list(str(scratch), pattern="*.md")
        assert "No files" in result

    def test_returns_not_found_for_missing_directory(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        result = fs_list(str(scratch / "nonexistent"))
        assert "not found" in result.lower() or "Directory not found" in result

    def test_returns_permission_error_outside_allowed(self, tmp_path: Path):
        outside = tmp_path / "forbidden"
        outside.mkdir()
        result = fs_list(str(outside))
        assert "Access denied" in result or "outside allowed" in result

    def test_shows_file_sizes(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        (scratch / "sized.md").write_text("12345", encoding="utf-8")

        result = fs_list(str(scratch))
        assert "bytes" in result
