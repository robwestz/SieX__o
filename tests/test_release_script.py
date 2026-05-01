"""Tests for scripts/release.py release automation."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Allow importing scripts.release even though scripts/ has no __init__.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# ruff: noqa: E402  (local path manipulation must precede these imports)
import scripts.release as release_mod  # noqa: E402
from scripts.release import (  # noqa: E402
    check_tag_absent,
    read_current_version,
    update_changelog,
    update_pyproject_version,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

PYPROJECT_TEMPLATE = """\
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "myproject"
version = "0.1.0"
description = "Test project"
"""

CHANGELOG_TEMPLATE = """\
# Changelog

## Unreleased

### Added

- Something new.

### Fixed

## [0.1.0] — 2026-01-01

### Added

- Initial release.
"""


@pytest.fixture()
def pyproject_file(tmp_path: Path) -> Path:
    """Create a scratch pyproject.toml for tests."""
    p = tmp_path / "pyproject.toml"
    p.write_text(PYPROJECT_TEMPLATE, encoding="utf-8")
    return p


@pytest.fixture()
def changelog_file(tmp_path: Path) -> Path:
    """Create a scratch CHANGELOG.md for tests."""
    c = tmp_path / "CHANGELOG.md"
    c.write_text(CHANGELOG_TEMPLATE, encoding="utf-8")
    return c


# ---------------------------------------------------------------------------
# T1 — module imports cleanly
# ---------------------------------------------------------------------------


def test_module_imports() -> None:
    """scripts.release must be importable without side-effects."""
    assert hasattr(release_mod, "main")
    assert hasattr(release_mod, "read_current_version")
    assert hasattr(release_mod, "update_pyproject_version")
    assert hasattr(release_mod, "update_changelog")
    assert hasattr(release_mod, "check_tag_absent")


# ---------------------------------------------------------------------------
# T2 — version extraction from a fake pyproject.toml
# ---------------------------------------------------------------------------


def test_read_current_version(pyproject_file: Path) -> None:
    """read_current_version extracts the version string correctly."""
    version = read_current_version(pyproject_file)
    assert version == "0.1.0"


def test_read_current_version_missing_field(tmp_path: Path) -> None:
    """read_current_version exits non-zero when version field is absent."""
    bad = tmp_path / "pyproject.toml"
    bad.write_text("[project]\nname = 'nover'\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc_info:
        read_current_version(bad)
    assert exc_info.value.code != 0


# ---------------------------------------------------------------------------
# T3 — pyproject.toml version field is updated correctly
# ---------------------------------------------------------------------------


def test_update_pyproject_version_writes_new_version(pyproject_file: Path) -> None:
    """update_pyproject_version rewrites the version field in pyproject.toml."""
    update_pyproject_version(pyproject_file, "2.0.0")
    result = read_current_version(pyproject_file)
    assert result == "2.0.0"


def test_update_pyproject_version_dry_run_does_not_mutate(pyproject_file: Path) -> None:
    """update_pyproject_version in dry-run mode must not modify the file."""
    original = pyproject_file.read_text(encoding="utf-8")
    update_pyproject_version(pyproject_file, "9.9.9", dry_run=True)
    assert pyproject_file.read_text(encoding="utf-8") == original


# ---------------------------------------------------------------------------
# T4 — CHANGELOG updated correctly
# ---------------------------------------------------------------------------


def test_update_changelog_promotes_unreleased(changelog_file: Path) -> None:
    """update_changelog renames ## Unreleased to ## [version] — date."""
    update_changelog(changelog_file, "0.2.0", "2026-05-01")
    text = changelog_file.read_text(encoding="utf-8")
    assert "## [0.2.0] — 2026-05-01" in text
    # A fresh Unreleased block must appear above the versioned heading.
    unreleased_pos = text.index("## Unreleased")
    versioned_pos = text.index("## [0.2.0]")
    assert unreleased_pos < versioned_pos


def test_update_changelog_dry_run_does_not_mutate(changelog_file: Path) -> None:
    """update_changelog in dry-run mode must not modify the file."""
    original = changelog_file.read_text(encoding="utf-8")
    update_changelog(changelog_file, "0.2.0", "2026-05-01", dry_run=True)
    assert changelog_file.read_text(encoding="utf-8") == original


def test_update_changelog_missing_unreleased_exits(tmp_path: Path) -> None:
    """update_changelog exits non-zero when ## Unreleased is absent."""
    bad = tmp_path / "CHANGELOG.md"
    bad.write_text("# Changelog\n\n## [0.1.0] — 2026-01-01\n\n- old\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc_info:
        update_changelog(bad, "0.2.0", "2026-05-01")
    assert exc_info.value.code != 0


# ---------------------------------------------------------------------------
# T5 — duplicate tag detected before any file mutation (fail-fast)
# ---------------------------------------------------------------------------


def test_check_tag_absent_exits_when_tag_exists(tmp_path: Path) -> None:
    """check_tag_absent exits non-zero when the tag is already present."""
    mock_result = MagicMock()
    mock_result.stdout = "v1.0.0\n"
    with patch("subprocess.run", return_value=mock_result):
        with pytest.raises(SystemExit) as exc_info:
            check_tag_absent("1.0.0", root=tmp_path)
    assert exc_info.value.code != 0


def test_check_tag_absent_passes_when_tag_missing(tmp_path: Path) -> None:
    """check_tag_absent does not raise when the tag does not exist."""
    mock_result = MagicMock()
    mock_result.stdout = ""
    with patch("subprocess.run", return_value=mock_result):
        # Must not raise.
        check_tag_absent("1.0.0", root=tmp_path)


# ---------------------------------------------------------------------------
# T6 — dirty repo aborts before mutations
# ---------------------------------------------------------------------------


def test_check_clean_repo_exits_on_dirty(tmp_path: Path) -> None:
    """check_clean_repo exits non-zero when git status reports uncommitted changes."""
    mock_result = MagicMock()
    mock_result.stdout = " M some_file.py\n"
    with patch("subprocess.run", return_value=mock_result):
        with pytest.raises(SystemExit) as exc_info:
            release_mod.check_clean_repo(root=tmp_path)
    assert exc_info.value.code != 0


def test_check_clean_repo_passes_on_clean(tmp_path: Path) -> None:
    """check_clean_repo does not raise when the working tree is clean."""
    mock_result = MagicMock()
    mock_result.stdout = ""
    with patch("subprocess.run", return_value=mock_result):
        release_mod.check_clean_repo(root=tmp_path)


# ---------------------------------------------------------------------------
# T7 — --dry-run prints next-steps and exits 0 (integration-level)
# ---------------------------------------------------------------------------


def test_dry_run_prints_next_steps(
    pyproject_file: Path,
    changelog_file: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """--dry-run must print next-steps and not modify any file."""
    # Point ROOT at tmp_path so the script uses our fixture files.
    tmp_root = pyproject_file.parent
    monkeypatch.setattr(release_mod, "ROOT", tmp_root)

    original_pyproject = pyproject_file.read_text(encoding="utf-8")
    original_changelog = changelog_file.read_text(encoding="utf-8")

    # Patch subprocess.run so git tag --list returns empty (tag absent).
    mock_result = MagicMock()
    mock_result.stdout = ""
    with patch("subprocess.run", return_value=mock_result):
        with patch("sys.argv", ["release.py", "1.0.0", "--dry-run"]):
            release_mod.main()

    captured = capsys.readouterr()
    assert "git push origin master --tags" in captured.out
    assert "twine upload dist/*" in captured.out
    # Files must be untouched.
    assert pyproject_file.read_text(encoding="utf-8") == original_pyproject
    assert changelog_file.read_text(encoding="utf-8") == original_changelog
