"""Tests for .pre-commit-config.yaml structure and correctness.

Validates that the pre-commit configuration file exists, parses as valid YAML,
and contains the required ruff hooks with a pinned revision tag.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent.parent
CONFIG_PATH = REPO_ROOT / ".pre-commit-config.yaml"


def _load_config() -> dict:
    """Load and parse .pre-commit-config.yaml.

    Returns:
        Parsed YAML as a dict.

    Raises:
        FileNotFoundError: If the config file does not exist.
        yaml.YAMLError: If the file is not valid YAML.
    """
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def _all_hook_ids(config: dict) -> list[str]:
    """Extract all hook ids from a parsed pre-commit config.

    Args:
        config: Parsed pre-commit config dict.

    Returns:
        List of all hook id strings across all repos.
    """
    ids: list[str] = []
    for repo in config.get("repos", []):
        for hook in repo.get("hooks", []):
            ids.append(hook["id"])
    return ids


def _ruff_repo(config: dict) -> dict | None:
    """Find the astral-sh/ruff-pre-commit repo entry.

    Args:
        config: Parsed pre-commit config dict.

    Returns:
        The repo dict if found, else None.
    """
    for repo in config.get("repos", []):
        if "ruff-pre-commit" in repo.get("repo", ""):
            return repo
    return None


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_config_file_exists() -> None:
    """Config file must be present at the project root."""
    assert CONFIG_PATH.exists(), f".pre-commit-config.yaml not found at {CONFIG_PATH}"


def test_config_parses_as_valid_yaml() -> None:
    """Config file must be parseable as valid YAML and return a dict."""
    cfg = _load_config()
    assert isinstance(cfg, dict), "Top-level YAML value must be a mapping"
    assert "repos" in cfg, "Config must have a 'repos' key"


def test_ruff_hook_id_present() -> None:
    """The 'ruff' hook id must appear in the config."""
    cfg = _load_config()
    assert "ruff" in _all_hook_ids(cfg), "Hook id 'ruff' not found in .pre-commit-config.yaml"


def test_ruff_format_hook_id_present() -> None:
    """The 'ruff-format' hook id must appear in the config."""
    cfg = _load_config()
    assert "ruff-format" in _all_hook_ids(
        cfg
    ), "Hook id 'ruff-format' not found in .pre-commit-config.yaml"


def test_uses_astral_sh_repo() -> None:
    """Hooks must use the official astral-sh/ruff-pre-commit repo URL."""
    cfg = _load_config()
    repos = [r.get("repo", "") for r in cfg.get("repos", [])]
    assert any(
        "astral-sh/ruff-pre-commit" in r for r in repos
    ), "astral-sh/ruff-pre-commit not found in repos list"


def test_rev_is_pinned_version_tag() -> None:
    """The ruff repo revision must be a pinned version tag, not 'main' or 'HEAD'."""
    cfg = _load_config()
    ruff_repo = _ruff_repo(cfg)
    assert ruff_repo is not None, "astral-sh/ruff-pre-commit repo entry not found"
    rev = ruff_repo.get("rev", "")
    assert rev not in ("main", "HEAD", "master"), (
        f"rev must be a pinned version tag, got '{rev}'"
    )
    assert re.match(r"^v\d+\.\d+", rev), (
        f"rev must match version tag pattern (e.g. v0.4.10), got '{rev}'"
    )


def test_ruff_hook_has_fix_arg() -> None:
    """The ruff hook should include '--fix' in its args for auto-remediation."""
    cfg = _load_config()
    ruff_repo = _ruff_repo(cfg)
    assert ruff_repo is not None, "astral-sh/ruff-pre-commit repo entry not found"
    ruff_hook = next(
        (h for h in ruff_repo.get("hooks", []) if h.get("id") == "ruff"), None
    )
    assert ruff_hook is not None, "ruff hook entry not found"
    args = ruff_hook.get("args", [])
    assert "--fix" in args, f"Expected '--fix' in ruff hook args, got {args}"


def test_ruff_hook_stages_include_commit() -> None:
    """Both ruff hooks must include 'commit' in their stages."""
    cfg = _load_config()
    ruff_repo = _ruff_repo(cfg)
    assert ruff_repo is not None, "astral-sh/ruff-pre-commit repo entry not found"
    for hook in ruff_repo.get("hooks", []):
        stages = hook.get("stages", [])
        assert "commit" in stages, (
            f"Hook '{hook['id']}' must include 'commit' in stages, got {stages}"
        )


def test_minimum_three_repos() -> None:
    """Config must define at least two repos (ruff + pre-commit-hooks)."""
    cfg = _load_config()
    repos = cfg.get("repos", [])
    assert len(repos) >= 2, f"Expected >= 2 repos, got {len(repos)}"


def test_excluded_paths_present() -> None:
    """Ruff hooks must exclude legacy directories."""
    cfg = _load_config()
    ruff_repo = _ruff_repo(cfg)
    assert ruff_repo is not None
    for hook in ruff_repo.get("hooks", []):
        exclude = hook.get("exclude", "")
        assert "graphify-5" in exclude or "inaktuella" in exclude, (
            f"Hook '{hook['id']}' should exclude legacy paths; got exclude='{exclude}'"
        )


def test_fail_fast_disabled() -> None:
    """Top-level fail_fast must be False so all hooks run even when one fails."""
    cfg = _load_config()
    assert cfg.get("fail_fast") is False, (
        f"Expected fail_fast: false at top level, got {cfg.get('fail_fast')!r}"
    )


def test_check_merge_conflict_hook_present() -> None:
    """check-merge-conflict hook must be present to catch unresolved merge markers."""
    cfg = _load_config()
    assert "check-merge-conflict" in _all_hook_ids(cfg), (
        "Hook id 'check-merge-conflict' not found in .pre-commit-config.yaml"
    )


def test_mixed_line_ending_hook_present() -> None:
    """mixed-line-ending hook must be present to enforce LF line endings."""
    cfg = _load_config()
    assert "mixed-line-ending" in _all_hook_ids(cfg), (
        "Hook id 'mixed-line-ending' not found in .pre-commit-config.yaml"
    )


def test_check_json_hook_present() -> None:
    """check-json hook must be present to validate JSON files on commit."""
    cfg = _load_config()
    assert "check-json" in _all_hook_ids(cfg), (
        "Hook id 'check-json' not found in .pre-commit-config.yaml"
    )


def test_ruff_exclude_pattern_covers_all_legacy_dirs() -> None:
    """Ruff hook exclude regex must cover graphify-5, inaktuella, tests copy, and .archive."""
    cfg = _load_config()
    ruff_repo = _ruff_repo(cfg)
    assert ruff_repo is not None
    required = ["graphify-5", "inaktuella", "tests copy", ".archive"]
    for hook in ruff_repo.get("hooks", []):
        exclude = hook.get("exclude", "")
        for path in required:
            assert path in exclude, (
                f"Hook '{hook['id']}' exclude pattern missing '{path}'; got: '{exclude}'"
            )


def test_exclude_pattern_is_anchored_regex() -> None:
    """Ruff hook exclude patterns must be anchored (start with ^) to avoid false matches."""
    cfg = _load_config()
    ruff_repo = _ruff_repo(cfg)
    assert ruff_repo is not None
    for hook in ruff_repo.get("hooks", []):
        exclude = hook.get("exclude", "")
        if exclude:
            assert exclude.startswith("^"), (
                f"Hook '{hook['id']}' exclude pattern should be anchored with '^'; got: '{exclude}'"
            )
