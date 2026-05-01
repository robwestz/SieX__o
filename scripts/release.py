"""Release automation script for SiE-X.

Bumps version in pyproject.toml, promotes the ## Unreleased block in CHANGELOG.md
to a dated version section, commits both files, and creates an annotated git tag.

Usage:
    python scripts/release.py <version> [--dry-run]

Example:
    python scripts/release.py 1.0.0 --dry-run
"""

from __future__ import annotations

import argparse
import logging
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent


def check_clean_repo(root: Path = ROOT) -> None:
    """Assert that the working tree has no uncommitted changes.

    Args:
        root: Repository root directory.

    Raises:
        SystemExit: If the repository is dirty.
    """
    result = subprocess.run(
        ["git", "status", "--porcelain"],
        check=True,
        capture_output=True,
        text=True,
        cwd=root,
    )
    if result.stdout.strip():
        logger.error("Working tree is dirty. Commit or stash changes before releasing.")
        sys.exit(1)
    logger.info("Working tree is clean.")


def read_current_version(pyproject_path: Path) -> str:
    """Read the [project] version field from a pyproject.toml file.

    Args:
        pyproject_path: Path to the pyproject.toml file.

    Returns:
        The version string (e.g. "0.2.0").

    Raises:
        SystemExit: If the version field cannot be found.
    """
    text = pyproject_path.read_text(encoding="utf-8")
    match = re.search(r'^\s*version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        logger.error("Could not find version field in %s", pyproject_path)
        sys.exit(1)
    return match.group(1)


def check_tag_absent(version: str, root: Path = ROOT) -> None:
    """Fail fast if the git tag for this version already exists.

    This check runs before any file mutations so that a duplicate-tag error
    never leaves the repository in a partially-modified state.

    Args:
        version: Version string such as "1.0.0" (tag will be "v1.0.0").
        root: Repository root directory.

    Raises:
        SystemExit: If the tag already exists.
    """
    tag = f"v{version}"
    result = subprocess.run(
        ["git", "tag", "--list", tag],
        check=True,
        capture_output=True,
        text=True,
        cwd=root,
    )
    if result.stdout.strip():
        logger.error("Tag %s already exists. Aborting before any file changes.", tag)
        sys.exit(1)
    logger.info("Tag %s does not yet exist — OK.", tag)


def update_pyproject_version(pyproject_path: Path, new_version: str, dry_run: bool = False) -> None:
    """Rewrite the version field in pyproject.toml.

    Args:
        pyproject_path: Path to pyproject.toml.
        new_version: Target version string.
        dry_run: When True, log the intended change but do not write.
    """
    text = pyproject_path.read_text(encoding="utf-8")
    new_text = re.sub(
        r'^(\s*version\s*=\s*)"[^"]+"',
        rf'\g<1>"{new_version}"',
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if dry_run:
        logger.info("[dry-run] would write version = %r to %s", new_version, pyproject_path)
        return
    pyproject_path.write_text(new_text, encoding="utf-8")
    logger.info("Updated %s -> version = %r", pyproject_path, new_version)


def update_changelog(
    changelog_path: Path,
    new_version: str,
    today: str,
    dry_run: bool = False,
) -> None:
    """Promote the ## Unreleased block to a versioned section in CHANGELOG.md.

    Renames "## Unreleased" to "## [<version>] — <YYYY-MM-DD>" and inserts a
    fresh empty "## Unreleased" block above it.

    Args:
        changelog_path: Path to CHANGELOG.md.
        new_version: Target version string.
        today: ISO date string (YYYY-MM-DD) for the release date.
        dry_run: When True, log intended changes but do not write.

    Raises:
        SystemExit: If "## Unreleased" is not found in the file.
    """
    text = changelog_path.read_text(encoding="utf-8")
    unreleased_heading = "## Unreleased"
    if unreleased_heading not in text:
        logger.error("No '## Unreleased' section found in %s", changelog_path)
        sys.exit(1)

    versioned_heading = f"## [{new_version}] — {today}"
    fresh_unreleased = (
        "## Unreleased\n\n"
        "### Added\n\n"
        "### Changed\n\n"
        "### Deprecated\n\n"
        "### Removed\n\n"
        "### Fixed\n\n"
        "### Security\n\n"
    )
    # Replace the single Unreleased heading with the versioned one.
    new_text = text.replace(unreleased_heading, versioned_heading, 1)
    # Prepend a fresh Unreleased block before the newly versioned heading.
    new_text = new_text.replace(versioned_heading, fresh_unreleased + versioned_heading, 1)

    if dry_run:
        logger.info(
            "[dry-run] would rename '## Unreleased' -> '%s' and insert fresh Unreleased block",
            versioned_heading,
        )
        return
    changelog_path.write_text(new_text, encoding="utf-8")
    logger.info("Updated %s: promoted Unreleased -> %s", changelog_path, versioned_heading)


def git_commit_and_tag(version: str, root: Path = ROOT, dry_run: bool = False) -> None:
    """Stage pyproject.toml and CHANGELOG.md, commit, and create an annotated tag.

    Args:
        version: Version string such as "1.0.0" (tag will be "v1.0.0").
        root: Repository root directory.
        dry_run: When True, log intended git operations but do not execute them.
    """
    tag = f"v{version}"
    files = ["pyproject.toml", "CHANGELOG.md"]

    if dry_run:
        logger.info("[dry-run] would git add %s", " ".join(files))
        logger.info("[dry-run] would git commit -m 'release: %s'", tag)
        logger.info("[dry-run] would git tag -a %s -m 'Release %s'", tag, tag)
        return

    subprocess.run(["git", "add"] + files, check=True, capture_output=True, text=True, cwd=root)
    subprocess.run(
        ["git", "commit", "-m", f"release: {tag}"],
        check=True,
        capture_output=True,
        text=True,
        cwd=root,
    )
    subprocess.run(
        ["git", "tag", "-a", tag, "-m", f"Release {tag}"],
        check=True,
        capture_output=True,
        text=True,
        cwd=root,
    )
    logger.info("Created annotated tag %s", tag)


def print_next_steps(version: str) -> None:
    """Print the manual push/upload commands to stdout.

    Args:
        version: Version string such as "1.0.0".
    """
    tag = f"v{version}"
    print("")
    print("Release preparation complete.")
    print("")
    print("Next steps (manual):")
    print("  git push origin master --tags")
    print("  twine upload dist/*")
    print("")
    print(f"Tag created: {tag}")


def main() -> None:
    """Entry point for the release script.

    Parses CLI arguments and orchestrates the release workflow:
    clean-check -> duplicate-tag check -> file mutations -> git commit + tag -> next-steps.
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    parser = argparse.ArgumentParser(
        description="Automate the SiE-X release process.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python scripts/release.py 1.0.0\n"
            "  python scripts/release.py 1.0.0 --dry-run\n"
        ),
    )
    parser.add_argument("version", help="New release version, e.g. 1.0.0")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print intended actions without modifying files or git state.",
    )
    args = parser.parse_args()

    version: str = args.version
    dry_run: bool = args.dry_run
    today: str = date.today().isoformat()

    pyproject_path = ROOT / "pyproject.toml"
    changelog_path = ROOT / "CHANGELOG.md"

    logger.info("Starting release for version %s (dry_run=%s)", version, dry_run)

    # --- Fail-fast checks (read-only, always run) ---
    if not dry_run:
        check_clean_repo(root=ROOT)

    check_tag_absent(version, root=ROOT)

    # --- File mutations (skipped in dry-run) ---
    update_pyproject_version(pyproject_path, version, dry_run=dry_run)
    update_changelog(changelog_path, version, today, dry_run=dry_run)

    # --- Git operations (skipped in dry-run) ---
    git_commit_and_tag(version, root=ROOT, dry_run=dry_run)

    # --- Always print next steps ---
    print_next_steps(version)


if __name__ == "__main__":
    main()
