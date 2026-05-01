"""Tests for CONTRIBUTING.md and CODE_OF_CONDUCT.md existence and content."""

from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_contributing_exists() -> None:
    """CONTRIBUTING.md must exist at project root."""
    assert (ROOT / "CONTRIBUTING.md").exists(), "CONTRIBUTING.md not found at project root"


def test_code_of_conduct_exists() -> None:
    """CODE_OF_CONDUCT.md must exist at project root."""
    assert (ROOT / "CODE_OF_CONDUCT.md").exists(), "CODE_OF_CONDUCT.md not found at project root"


def test_contributing_contains_pytest_tests() -> None:
    """CONTRIBUTING.md must contain the exact substring 'pytest tests/'."""
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "pytest tests/" in text, "CONTRIBUTING.md missing 'pytest tests/' substring"


def test_contributing_references_quality_bar() -> None:
    """CONTRIBUTING.md must reference _QUALITY_BAR.md."""
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "_QUALITY_BAR.md" in text, "CONTRIBUTING.md missing reference to _QUALITY_BAR.md"


def test_code_of_conduct_contains_contributor_covenant() -> None:
    """CODE_OF_CONDUCT.md must contain the string 'Contributor Covenant'."""
    text = (ROOT / "CODE_OF_CONDUCT.md").read_text(encoding="utf-8")
    assert "Contributor Covenant" in text, "CODE_OF_CONDUCT.md missing 'Contributor Covenant'"


def test_code_of_conduct_contains_enforcement_contact() -> None:
    """CODE_OF_CONDUCT.md must name the enforcement contact email."""
    text = (ROOT / "CODE_OF_CONDUCT.md").read_text(encoding="utf-8")
    assert "analys@camjo.se" in text, "CODE_OF_CONDUCT.md missing enforcement contact email"


def test_code_of_conduct_contact_on_own_line() -> None:
    """Contact email must appear on its own line so it is grep-able."""
    lines = (ROOT / "CODE_OF_CONDUCT.md").read_text(encoding="utf-8").splitlines()
    contact_lines = [line for line in lines if "analys@camjo.se" in line]
    assert contact_lines, "analys@camjo.se not found in CODE_OF_CONDUCT.md"
    # Accept lines that are *only* the contact: label + email, or just the bare email
    assert all(
        line.strip().startswith("Contact:") or line.strip() in {"`analys@camjo.se`", "analys@camjo.se"}
        for line in contact_lines
    ), f"Contact email not on its own dedicated line: {contact_lines}"


def test_contributing_cross_references_exist() -> None:
    """Files referenced in CONTRIBUTING.md must actually exist in the repo."""
    referenced = [
        "AGENTS.md",
        "ARCHITECTURE.md",
        "CODE_OF_CONDUCT.md",
        "docs/tasks/_QUALITY_BAR.md",
    ]
    missing = [p for p in referenced if not (ROOT / p).exists()]
    assert not missing, f"CONTRIBUTING.md references files that do not exist: {missing}"


def test_contributing_documents_agent_task_spec_process() -> None:
    """CONTRIBUTING.md must explain the docs/tasks/T*.md agent-driven workflow."""
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "docs/tasks/" in text, (
        "CONTRIBUTING.md must reference docs/tasks/ so AI agents know where task specs live"
    )
    assert "T*.md" in text, (
        "CONTRIBUTING.md must mention T*.md task spec naming convention for agent contributions"
    )
