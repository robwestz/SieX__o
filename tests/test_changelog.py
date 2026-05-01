"""Tests for CHANGELOG.md — Keep-a-Changelog 1.0.0 format compliance.

Verifies that CHANGELOG.md at project root satisfies the T27 acceptance rubric:
file exists, starts with ``# Changelog``, contains required sections, and has
a properly formatted ``[0.1.0]`` release entry with an ISO-8601 date.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _read_changelog() -> str:
    """Return the full text of the project-root CHANGELOG.md.

    Returns:
        Content of CHANGELOG.md as a string.

    Raises:
        FileNotFoundError: If CHANGELOG.md does not exist at the project root.
    """
    root = Path(__file__).parent.parent
    return (root / "CHANGELOG.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Tests — structure
# ---------------------------------------------------------------------------

def test_changelog_file_exists() -> None:
    """CHANGELOG.md must exist at the project root."""
    root = Path(__file__).parent.parent
    assert (root / "CHANGELOG.md").exists(), "CHANGELOG.md not found at project root"


def test_changelog_starts_with_heading() -> None:
    """File must begin with the '# Changelog' heading (no leading whitespace)."""
    text = _read_changelog()
    assert text.startswith("# Changelog"), (
        "CHANGELOG.md must start with '# Changelog'"
    )


def test_unreleased_section_present() -> None:
    """File must contain an '## Unreleased' section."""
    text = _read_changelog()
    assert "## Unreleased" in text, "'## Unreleased' section missing from CHANGELOG.md"


def test_unreleased_has_added_changed_fixed_subsections() -> None:
    """The Unreleased section must contain ### Added, ### Changed, ### Fixed subsections."""
    text = _read_changelog()
    for subsection in ("### Added", "### Changed", "### Fixed"):
        assert subsection in text, f"'{subsection}' subsection missing from CHANGELOG.md"


def test_v010_section_present() -> None:
    """File must contain a '## [0.1.0]' versioned release section."""
    text = _read_changelog()
    assert "## [0.1.0]" in text, "'## [0.1.0]' section missing from CHANGELOG.md"


def test_v010_has_iso_date() -> None:
    """The [0.1.0] heading must include a valid ISO-8601 calendar date (YYYY-MM-DD).

    Uses ``date.fromisoformat`` so that structurally-correct but impossible dates
    (e.g. ``2026-02-30``) are rejected.
    """
    text = _read_changelog()
    # Match "## [0.1.0] — YYYY-MM-DD" (em-dash or regular dash variants)
    pattern = r"## \[0\.1\.0\].*?(\d{4}-\d{2}-\d{2})"
    match = re.search(pattern, text)
    assert match is not None, (
        "'## [0.1.0]' heading does not contain an ISO-8601 date (YYYY-MM-DD)"
    )
    date_str = match.group(1)
    try:
        date.fromisoformat(date_str)
    except ValueError as exc:
        raise AssertionError(
            f"Date '{date_str}' in '## [0.1.0]' is not a valid calendar date: {exc}"
        ) from exc


def test_all_version_dates_are_valid_iso() -> None:
    """Every versioned section heading must carry a valid ISO-8601 calendar date."""
    text = _read_changelog()
    # Find all "## [X.Y.Z] — YYYY-MM-DD" lines
    pattern = r"## \[\d+\.\d+\.\d+\].*?(\d{4}-\d{2}-\d{2})"
    for match in re.finditer(pattern, text):
        date_str = match.group(1)
        try:
            date.fromisoformat(date_str)
        except ValueError as exc:
            raise AssertionError(
                f"Date '{date_str}' in a version heading is not a valid calendar date: {exc}"
            ) from exc


def test_v010_has_added_bullet() -> None:
    """The [0.1.0] section must contain at least one bullet under ### Added."""
    text = _read_changelog()
    # Find the [0.1.0] section — everything from ## [0.1.0] to the next ## heading or end
    section_match = re.search(
        r"(## \[0\.1\.0\].*?)(?=^## |\Z)",
        text,
        re.DOTALL | re.MULTILINE,
    )
    assert section_match is not None, "'## [0.1.0]' section not found"
    section = section_match.group(1)

    added_match = re.search(r"### Added\s*\n(.*?)(?=###|\Z)", section, re.DOTALL)
    assert added_match is not None, "'### Added' subsection not found inside [0.1.0]"
    added_content = added_match.group(1)
    bullets = [line for line in added_content.splitlines() if line.strip().startswith("-")]
    assert len(bullets) >= 1, (
        "No bullet points found under '### Added' in the [0.1.0] section"
    )


def test_footer_contains_keep_a_changelog_link() -> None:
    """Footer must contain the Keep-a-Changelog reference link."""
    text = _read_changelog()
    assert "[Keep a Changelog]: https://keepachangelog.com/en/1.0.0/" in text, (
        "Reference link '[Keep a Changelog]: https://keepachangelog.com/en/1.0.0/' "
        "missing from CHANGELOG.md"
    )


def test_unreleased_appears_before_versioned_sections() -> None:
    """'## Unreleased' must appear before any versioned section like '## [0.1.0]'."""
    text = _read_changelog()
    unreleased_pos = text.find("## Unreleased")
    v010_pos = text.find("## [0.1.0]")
    assert unreleased_pos != -1, "'## Unreleased' not found"
    assert v010_pos != -1, "'## [0.1.0]' not found"
    assert unreleased_pos < v010_pos, (
        "'## Unreleased' must appear before '## [0.1.0]'"
    )


def test_contributor_html_comment_present() -> None:
    """File must contain the contributor-guidance HTML comment near the top.

    The comment explains the Keep-a-Changelog workflow so contributors and
    agents don't have to guess the release-rename procedure.
    """
    text = _read_changelog()
    comment_start = text.find("<!--")
    assert comment_start != -1, "Contributor-guidance HTML comment ('<!--') not found"
    assert comment_start < 500, (
        "Contributor-guidance HTML comment must appear near the top of the file "
        f"(found at position {comment_start}, expected < 500)"
    )
    assert "keepachangelog.com" in text[:500], (
        "Contributor-guidance comment must reference keepachangelog.com URL"
    )


def test_v020_section_present() -> None:
    """File must contain a '## [0.2.0]' section matching pyproject.toml version."""
    text = _read_changelog()
    assert "## [0.2.0]" in text, (
        "'## [0.2.0]' section missing — pyproject.toml declares version 0.2.0 "
        "so CHANGELOG must document it"
    )


def test_unreleased_has_all_six_kac_subsections() -> None:
    """The Unreleased section must contain all 6 Keep-a-Changelog subsection types."""
    text = _read_changelog()
    # Grab content from ## Unreleased to the next ## heading
    unreleased_match = re.search(
        r"(^## Unreleased\s*$.*?)(?=^## |\Z)",
        text,
        re.DOTALL | re.MULTILINE,
    )
    assert unreleased_match is not None, "'## Unreleased' section not found"
    section = unreleased_match.group(1)
    for subsection in ("### Added", "### Changed", "### Deprecated", "### Removed", "### Fixed", "### Security"):
        assert subsection in section, (
            f"'{subsection}' missing from '## Unreleased' — "
            "Keep-a-Changelog recommends all 6 subsection types be ready"
        )
