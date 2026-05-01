"""Tests for Docker configuration files — T24 acceptance rubric.

Verifies that ``Dockerfile``, ``docker-compose.yml``, and ``.dockerignore``
satisfy the T24 DoD without requiring a Docker daemon. All assertions are
pure file-content checks.
"""

from __future__ import annotations

from pathlib import Path

import yaml

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_ROOT = Path(__file__).parent.parent


def _dockerfile_text() -> str:
    """Return the full text of the project-root Dockerfile.

    Returns:
        Content of Dockerfile as a string.

    Raises:
        FileNotFoundError: If Dockerfile does not exist at the project root.
    """
    return (_ROOT / "Dockerfile").read_text(encoding="utf-8")


def _compose_data() -> dict:
    """Parse and return docker-compose.yml as a dictionary.

    Returns:
        Parsed YAML content of docker-compose.yml.

    Raises:
        FileNotFoundError: If docker-compose.yml does not exist.
        yaml.YAMLError: If the file contains invalid YAML.
    """
    return yaml.safe_load((_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))


def _dockerignore_text() -> str:
    """Return the full text of the project-root .dockerignore.

    Returns:
        Content of .dockerignore as a string.

    Raises:
        FileNotFoundError: If .dockerignore does not exist at the project root.
    """
    return (_ROOT / ".dockerignore").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Dockerfile tests
# ---------------------------------------------------------------------------


def test_dockerfile_exists() -> None:
    """Dockerfile must exist at the project root."""
    assert (_ROOT / "Dockerfile").exists(), "Dockerfile not found at project root"


def test_dockerfile_base_image_python311_slim() -> None:
    """First non-comment non-blank line must be FROM python:3.11-slim."""
    text = _dockerfile_text()
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            assert stripped.startswith("FROM python:3.11-slim"), (
                f"First non-comment line must be 'FROM python:3.11-slim ...', got: {stripped!r}"
            )
            break
    else:
        raise AssertionError("Dockerfile has no non-comment lines")


def test_dockerfile_contains_from_python311_slim() -> None:
    """Dockerfile must contain the string 'FROM python:3.11-slim'."""
    assert "FROM python:3.11-slim" in _dockerfile_text(), (
        "Dockerfile must contain 'FROM python:3.11-slim'"
    )


def test_dockerfile_has_user_directive() -> None:
    """Dockerfile must contain a USER directive with a non-root username."""
    text = _dockerfile_text()
    user_lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip().startswith("USER ") and not line.strip().startswith("#")
    ]
    assert len(user_lines) >= 1, "Dockerfile has no USER directive"
    # Ensure none of the USER directives set root
    for ul in user_lines:
        username = ul.split(None, 1)[1].strip()
        assert username not in ("root", "0"), (
            f"USER directive must not set root user, found: {ul!r}"
        )


def test_dockerfile_has_appuser() -> None:
    """Dockerfile must create and use 'appuser' as the non-root runtime user."""
    text = _dockerfile_text()
    assert "useradd" in text and "appuser" in text, (
        "Dockerfile must create 'appuser' via RUN useradd"
    )
    assert "USER appuser" in text, "Dockerfile must switch to 'USER appuser'"


def test_dockerfile_has_healthcheck() -> None:
    """Dockerfile must contain a HEALTHCHECK directive pointing at /healthz."""
    text = _dockerfile_text()
    assert "HEALTHCHECK" in text, "Dockerfile missing HEALTHCHECK directive"
    assert "/healthz" in text, "HEALTHCHECK must reference the /healthz endpoint"


def test_dockerfile_multi_stage_build() -> None:
    """Dockerfile must use a multi-stage build (builder + runtime stages)."""
    text = _dockerfile_text()
    from_lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip().upper().startswith("FROM") and not line.strip().startswith("#")
    ]
    assert len(from_lines) >= 2, (
        f"Dockerfile must have at least 2 FROM lines (multi-stage), found: {from_lines}"
    )


def test_dockerfile_cmd_uses_correct_app_module() -> None:
    """CMD must run sie_x_graphify.main:app via uvicorn."""
    text = _dockerfile_text()
    assert "sie_x_graphify.main:app" in text, (
        "CMD must reference 'sie_x_graphify.main:app'"
    )


# ---------------------------------------------------------------------------
# docker-compose.yml tests
# ---------------------------------------------------------------------------


def test_compose_file_exists() -> None:
    """docker-compose.yml must exist at the project root."""
    assert (_ROOT / "docker-compose.yml").exists(), (
        "docker-compose.yml not found at project root"
    )


def test_compose_yaml_is_valid() -> None:
    """docker-compose.yml must parse as valid YAML without errors."""
    data = _compose_data()
    assert isinstance(data, dict), "docker-compose.yml must be a YAML mapping at the top level"


def test_compose_has_siex_service() -> None:
    """docker-compose.yml must define a 'siex' service."""
    data = _compose_data()
    services = data.get("services", {})
    assert "siex" in services, (
        f"docker-compose.yml must define a 'siex' service; found: {list(services.keys())}"
    )


def test_compose_siex_exposes_port_8000() -> None:
    """The 'siex' service must expose port 8000:8000."""
    data = _compose_data()
    ports = data["services"]["siex"].get("ports", [])
    port_strings = [str(p) for p in ports]
    assert any("8000" in p for p in port_strings), (
        f"siex service must expose port 8000, found ports: {port_strings}"
    )


def test_compose_has_named_volume_graph_data() -> None:
    """docker-compose.yml must define a top-level named volume 'graph-data'."""
    data = _compose_data()
    volumes = data.get("volumes", {})
    assert "graph-data" in volumes, (
        f"docker-compose.yml must define named volume 'graph-data'; found: {list(volumes.keys())}"
    )


def test_compose_mounts_graph_data_at_graphify_out() -> None:
    """The 'siex' service must mount graph-data at /app/graphify-out."""
    data = _compose_data()
    service_volumes = data["services"]["siex"].get("volumes", [])
    volume_strings = [str(v) for v in service_volumes]
    assert any("graphify-out" in v for v in volume_strings), (
        f"siex service must mount a volume at /app/graphify-out; found: {volume_strings}"
    )
    assert any("graph-data" in v for v in volume_strings), (
        f"siex service must use the 'graph-data' named volume; found: {volume_strings}"
    )


def test_compose_has_env_file() -> None:
    """The 'siex' service must reference an env_file for secrets."""
    data = _compose_data()
    siex = data["services"]["siex"]
    assert "env_file" in siex, "siex service must declare 'env_file' for environment variables"


# ---------------------------------------------------------------------------
# .dockerignore tests
# ---------------------------------------------------------------------------


def test_dockerignore_exists() -> None:
    """.dockerignore must exist at the project root."""
    assert (_ROOT / ".dockerignore").exists(), ".dockerignore not found at project root"


def test_dockerignore_excludes_graphify5() -> None:
    """.dockerignore must exclude graphify-5/."""
    text = _dockerignore_text()
    assert "graphify-5/" in text, ".dockerignore must contain 'graphify-5/'"


def test_dockerignore_excludes_inaktuella() -> None:
    """.dockerignore must exclude inaktuella/."""
    text = _dockerignore_text()
    assert "inaktuella/" in text, ".dockerignore must contain 'inaktuella/'"


def test_dockerignore_excludes_tests_copy() -> None:
    """.dockerignore must exclude 'tests copy/'."""
    text = _dockerignore_text()
    assert "tests copy/" in text, ".dockerignore must contain 'tests copy/'"


def test_dockerignore_excludes_graphify_out() -> None:
    """.dockerignore must exclude graphify-out/ (mounted as volume at runtime)."""
    text = _dockerignore_text()
    assert "graphify-out/" in text, ".dockerignore must contain 'graphify-out/'"


def test_dockerignore_excludes_pytest_tmp() -> None:
    """.dockerignore must exclude .pytest_tmp/."""
    text = _dockerignore_text()
    assert ".pytest_tmp/" in text, ".dockerignore must contain '.pytest_tmp/'"


# ---------------------------------------------------------------------------
# r2 hardening tests
# ---------------------------------------------------------------------------


def test_dockerfile_no_cache_dir_flag() -> None:
    """pip install must use --no-cache-dir to keep the image lean.

    Returns:
        None

    Raises:
        AssertionError: If --no-cache-dir is absent from the Dockerfile.
    """
    assert "--no-cache-dir" in _dockerfile_text(), (
        "Dockerfile pip install must include --no-cache-dir to minimise image size"
    )


def test_dockerfile_expose_port_8000() -> None:
    """Dockerfile must EXPOSE port 8000 explicitly.

    Returns:
        None

    Raises:
        AssertionError: If EXPOSE 8000 is absent.
    """
    text = _dockerfile_text()
    expose_lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip().upper().startswith("EXPOSE") and not line.strip().startswith("#")
    ]
    assert any("8000" in el for el in expose_lines), (
        f"Dockerfile must contain 'EXPOSE 8000'; found EXPOSE lines: {expose_lines}"
    )


def test_dockerfile_copies_graphify5() -> None:
    """Dockerfile must copy graphify-5/ into the image.

    sie_x_graphify/main.py bootstraps graphify-5/ onto sys.path at startup;
    the directory must be present inside the container or imports will fail.

    Returns:
        None

    Raises:
        AssertionError: If no COPY instruction targeting graphify-5 is found.
    """
    text = _dockerfile_text()
    copy_lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip().upper().startswith("COPY") and "graphify-5" in line
    ]
    assert len(copy_lines) >= 1, (
        "Dockerfile must COPY graphify-5/ into the image "
        "(required by sie_x_graphify/main.py sys.path bootstrap)"
    )


def test_compose_restart_policy() -> None:
    """The 'siex' service must declare 'restart: unless-stopped'.

    Returns:
        None

    Raises:
        AssertionError: If restart policy is missing or set to a different value.
    """
    data = _compose_data()
    siex = data["services"]["siex"]
    restart = siex.get("restart", "")
    assert restart == "unless-stopped", (
        f"siex service must set 'restart: unless-stopped', found: {restart!r}"
    )


# ---------------------------------------------------------------------------
# r3 hardening tests
# ---------------------------------------------------------------------------


def test_dockerfile_layer_order_pyproject_before_source() -> None:
    """pyproject.toml must be COPYed before sie_x_graphify/ to preserve build cache.

    If pyproject.toml is copied after application source, any metadata-only
    change (version bump, tool config) invalidates the more expensive
    sie_x_graphify/ layer unnecessarily.

    Returns:
        None

    Raises:
        AssertionError: If pyproject.toml COPY appears after sie_x_graphify/ COPY.
    """
    text = _dockerfile_text()
    lines = text.splitlines()
    pyproject_idx = next(
        (i for i, ln in enumerate(lines) if "COPY" in ln and "pyproject.toml" in ln),
        None,
    )
    source_idx = next(
        (i for i, ln in enumerate(lines) if "COPY" in ln and "sie_x_graphify/" in ln),
        None,
    )
    assert pyproject_idx is not None, "Dockerfile must have a COPY for pyproject.toml"
    assert source_idx is not None, "Dockerfile must have a COPY for sie_x_graphify/"
    assert pyproject_idx < source_idx, (
        f"COPY pyproject.toml (line {pyproject_idx + 1}) must appear before "
        f"COPY sie_x_graphify/ (line {source_idx + 1}) to maximise layer-cache reuse"
    )


def test_compose_log_driver_json_file() -> None:
    """The 'siex' service must configure json-file logging to cap disk usage.

    Without a log driver config, Docker defaults to unbounded json-file logs
    that can fill the disk in production. max-size + max-file cap growth.

    Returns:
        None

    Raises:
        AssertionError: If logging driver or size cap options are missing.
    """
    data = _compose_data()
    siex = data["services"]["siex"]
    logging_cfg = siex.get("logging", {})
    assert logging_cfg.get("driver") == "json-file", (
        "siex service must set logging.driver to 'json-file' to prevent "
        f"unbounded log growth; found: {logging_cfg!r}"
    )
    options = logging_cfg.get("options", {})
    assert "max-size" in options, (
        "siex service logging options must include 'max-size' to cap log file size"
    )
    assert "max-file" in options, (
        "siex service logging options must include 'max-file' to cap number of log files"
    )
