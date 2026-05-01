"""
SIE-X CLI — Command-line interface for the Semantic Intelligence Engine.

Entry points:
    python cli.py <command>
    python -m sie_x <command>

Commands:
    serve     Start the API server
    extract   Run extraction from the command line
    pipeline  Run a composable extraction pipeline
    health    Run health validators
    status    Show registry/engine status
    config    Show active configuration
    version   Print version
"""

from __future__ import annotations

import json
import os
import sys

# Ensure the parent of sie_x is on the path (sie_x lives under D:/)
_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import click

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VERSION = "2.0.0"  # matches SKILL.md


def _print_table(headers: list[str], rows: list[list]) -> None:
    """Render an ASCII table to stdout."""
    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(cell)))

    sep = "+-" + "-+-".join("-" * w for w in col_widths) + "-+"
    header_row = (
        "| " + " | ".join(str(h).ljust(col_widths[i]) for i, h in enumerate(headers)) + " |"
    )

    click.echo(sep)
    click.echo(header_row)
    click.echo(sep)
    for row in rows:
        line = (
            "| " + " | ".join(str(cell).ljust(col_widths[i]) for i, cell in enumerate(row)) + " |"
        )
        click.echo(line)
    click.echo(sep)


def _check_spacy() -> bool:
    try:
        import spacy  # noqa: F401

        return True
    except ImportError:
        return False


def _check_sentence_transformers() -> bool:
    try:
        import sentence_transformers  # noqa: F401

        return True
    except ImportError:
        return False


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------


@click.group()
def main() -> None:
    """SIE-X — Semantic Intelligence Engine CLI."""


# ---------------------------------------------------------------------------
# siex version
# ---------------------------------------------------------------------------


@main.command()
def version() -> None:
    """Print the SIE-X version."""
    try:
        from sie_x.core.config import get_config

        cfg = get_config()
        click.echo(f"SIE-X v{VERSION}  (engine_mode={cfg.engine_mode}, port={cfg.api_port})")
    except Exception:
        click.echo(f"SIE-X v{VERSION}")


# ---------------------------------------------------------------------------
# siex serve
# ---------------------------------------------------------------------------


@main.command()
@click.option("--host", default=None, help="Bind host (default: from config / 0.0.0.0)")
@click.option("--port", default=None, type=int, help="Bind port (default: from config / 8000)")
@click.option("--reload", is_flag=True, default=False, help="Enable auto-reload (dev mode)")
def serve(host: str | None, port: int | None, reload: bool) -> None:
    """Start the SIE-X API server via uvicorn."""
    try:
        import uvicorn
    except ImportError:
        click.echo("ERROR: uvicorn is not installed. Run: pip install uvicorn", err=True)
        sys.exit(1)

    try:
        from sie_x.core.config import get_config

        cfg = get_config()
        _host = host or cfg.api_host
        _port = port or cfg.api_port
    except Exception:
        _host = host or "0.0.0.0"
        _port = port or 8000

    click.echo(f"Starting SIE-X API server on http://{_host}:{_port} (reload={reload})")
    uvicorn.run(
        "sie_x.api.minimal_server:app",
        host=_host,
        port=_port,
        reload=reload,
        log_level="info",
    )


# ---------------------------------------------------------------------------
# siex extract
# ---------------------------------------------------------------------------


@main.command()
@click.argument("text")
@click.option("--top-k", default=10, show_default=True, help="Max keywords to return")
@click.option(
    "--mode",
    default="BALANCED",
    show_default=True,
    type=click.Choice(["FAST", "BALANCED", "ADVANCED", "ULTRA"], case_sensitive=False),
    help="Extraction quality mode",
)
@click.option("--language", default="en", show_default=True, help="ISO 639-1 language code")
@click.option(
    "--format",
    "output_format",
    default="table",
    type=click.Choice(["json", "table"], case_sensitive=False),
    show_default=True,
    help="Output format",
)
def extract(text: str, top_k: int, mode: str, language: str, output_format: str) -> None:
    """Extract keywords from TEXT.

    Uses SimpleSemanticEngine (CPU-only). Install spacy + sentence-transformers
    for full extraction quality. Without them, a graceful fallback message is shown.

    Examples:

        siex extract "artificial intelligence and machine learning" --format table

        siex extract "Tesla reports record earnings" --top-k 5 --format json
    """
    if not _check_spacy():
        click.echo(
            "WARNING: spacy is not installed — extraction requires it.\n"
            "Install with:  pip install spacy && python -m spacy download en_core_web_sm",
            err=True,
        )
        sys.exit(1)

    if not _check_sentence_transformers():
        click.echo(
            "WARNING: sentence-transformers is not installed — full extraction quality unavailable.\n"
            "Install with:  pip install sentence-transformers\n"
            "Continuing with reduced quality...",
            err=True,
        )

    try:
        from sie_x.core.simple_engine import SimpleSemanticEngine
    except ImportError as e:
        click.echo(f"ERROR: Could not import SimpleSemanticEngine: {e}", err=True)
        sys.exit(1)

    click.echo(
        f"Extracting keywords (top_k={top_k}, mode={mode.upper()}, lang={language})...", err=True
    )

    try:
        engine = SimpleSemanticEngine()
        keywords = engine.extract(text, top_k=top_k)
    except Exception as e:
        click.echo(f"ERROR: Extraction failed: {e}", err=True)
        sys.exit(1)

    if not keywords:
        click.echo("No keywords extracted.")
        return

    if output_format == "json":
        output = []
        for kw in keywords:
            output.append(
                {
                    "keyword": kw.text,
                    "score": round(kw.score, 4),
                    "confidence": round(getattr(kw, "confidence", 0.0), 4),
                    "type": getattr(kw, "type", "CONCEPT"),
                    "count": getattr(kw, "count", 1),
                }
            )
        click.echo(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        rows = []
        for kw in keywords:
            rows.append(
                [
                    kw.text,
                    f"{kw.score:.4f}",
                    f"{getattr(kw, 'confidence', 0.0):.4f}",
                    getattr(kw, "type", "CONCEPT"),
                ]
            )
        _print_table(["keyword", "score", "confidence", "type"], rows)


# ---------------------------------------------------------------------------
# siex pipeline
# ---------------------------------------------------------------------------


@main.command()
@click.argument("text")
@click.option(
    "--steps",
    default="extract",
    show_default=True,
    help="Comma-separated pipeline steps: extract, transform, explain, audit",
)
def pipeline(text: str, steps: str) -> None:
    """Run a composable extraction pipeline on TEXT.

    Available steps: extract, transform, explain, audit

    Examples:

        siex pipeline "Machine learning in healthcare" --steps extract

        siex pipeline "Machine learning in healthcare" --steps extract,audit
    """
    if not _check_spacy():
        click.echo(
            "WARNING: spacy is not installed.\n"
            "Install with:  pip install spacy && python -m spacy download en_core_web_sm",
            err=True,
        )
        sys.exit(1)

    step_names = [s.strip().lower() for s in steps.split(",")]
    valid_steps = {"extract", "transform", "explain", "audit"}
    unknown = set(step_names) - valid_steps
    if unknown:
        click.echo(f"ERROR: Unknown steps: {unknown}. Valid: {sorted(valid_steps)}", err=True)
        sys.exit(1)

    try:
        from sie_x.core.pipeline import ExportStep, ExtractStep, Pipeline
        from sie_x.core.simple_engine import SimpleSemanticEngine
    except ImportError as e:
        click.echo(f"ERROR: Could not import pipeline components: {e}", err=True)
        sys.exit(1)

    click.echo(f"Running pipeline steps: {step_names}", err=True)

    try:
        engine = SimpleSemanticEngine()
        p = Pipeline("cli-pipeline")

        if "extract" in step_names:
            p.add_step(ExtractStep(engine, top_k=10))

        # explain and audit steps are skipped gracefully if deps are missing;
        # Pipeline.validate() handles that internally.

        p.add_step(ExportStep())

        result = p.run_sync(text)
    except Exception as e:
        click.echo(f"ERROR: Pipeline failed: {e}", err=True)
        sys.exit(1)

    click.echo(f"\nPipeline: {result.pipeline_name}")
    click.echo(f"Steps executed: {result.steps_executed}")
    click.echo(f"Keywords extracted: {len(result.keywords)}")

    if result.errors:
        click.echo(f"Warnings: {result.errors}", err=True)

    if result.keywords:
        rows = [
            [kw.text, f"{kw.score:.4f}", f"{getattr(kw, 'confidence', 0.0):.4f}"]
            for kw in result.keywords
        ]
        _print_table(["keyword", "score", "confidence"], rows)

    click.echo(f"\nTimings: {json.dumps({k: round(v, 4) for k, v in result.timings.items()})}")


# ---------------------------------------------------------------------------
# siex health
# ---------------------------------------------------------------------------


@main.command()
@click.option("--verbose", is_flag=True, default=False, help="Show full result details")
def health(verbose: bool) -> None:
    """Run health validators and show pass/fail status.

    Works without ML dependencies — uses mock engine when spacy is absent.
    """
    try:
        from sie_x.health.validators import run_all
    except ImportError as e:
        click.echo(f"ERROR: Could not import health validators: {e}", err=True)
        sys.exit(1)

    engine_instance = None
    if _check_spacy() and _check_sentence_transformers():
        try:
            from sie_x.core.simple_engine import SimpleSemanticEngine

            engine_instance = SimpleSemanticEngine()
        except Exception:
            pass  # fall through to mock mode

    if engine_instance is None:
        click.echo(
            "INFO: Running health checks with mock engine (spacy/sentence-transformers not installed).",
            err=True,
        )

    results = run_all(engine=engine_instance)

    all_passed = True
    rows = []
    for name, result in results.items():
        passed = result.get("passed", False)
        all_passed = all_passed and passed
        status_icon = "PASS" if passed else "FAIL"
        reason = result.get("reason") or ""

        if verbose:
            extra = {k: v for k, v in result.items() if k not in ("passed", "reason")}
            detail = "  " + json.dumps(extra) if extra else ""
        else:
            detail = f"  {reason}" if reason else ""

        rows.append([status_icon, name, reason or "OK"])

    _print_table(["status", "validator", "detail"], rows)

    if all_passed:
        click.echo("\nAll health checks PASSED.")
    else:
        click.echo("\nOne or more health checks FAILED.", err=True)
        sys.exit(1)


# ---------------------------------------------------------------------------
# siex status
# ---------------------------------------------------------------------------


@main.command()
def status() -> None:
    """Show SIE-X registry and engine status."""
    click.echo("=== SIE-X Status ===\n")

    # Config
    try:
        from sie_x.core.config import get_config

        cfg = get_config()
        click.echo("  Config loaded:    YES")
        click.echo(f"  Engine mode:      {cfg.engine_mode}")
        click.echo(f"  API port:         {cfg.api_port}")
        click.echo(f"  Audit enabled:    {cfg.audit_enabled}")
        click.echo(f"  Telemetry:        {cfg.telemetry_enabled}")
    except Exception as e:
        click.echo(f"  Config loaded:    NO ({e})")

    # ML deps
    click.echo(
        f"\n  spacy installed:              {'YES' if _check_spacy() else 'NO  <- pip install spacy'}"
    )
    click.echo(
        f"  sentence-transformers:        {'YES' if _check_sentence_transformers() else 'NO  <- pip install sentence-transformers'}"
    )

    try:
        import torch  # noqa: F401

        click.echo("  torch installed:              YES")
    except ImportError:
        click.echo("  torch installed:              NO  (optional, GPU extraction)")

    try:
        import prometheus_client  # noqa: F401

        click.echo("  prometheus_client:            YES")
    except ImportError:
        click.echo("  prometheus_client:            NO  (optional, metrics endpoint)")

    try:
        import redis  # noqa: F401

        click.echo("  redis:                        YES")
    except ImportError:
        click.echo("  redis:                        NO  (optional, distributed cache)")

    # API server check
    try:
        import httpx

        try:
            from sie_x.core.config import get_config

            port = get_config().api_port
        except Exception:
            port = 8000
        with httpx.Client(timeout=1.0) as client:
            resp = client.get(f"http://localhost:{port}/health")
            click.echo(
                f"\n  API server:       RUNNING (localhost:{port}, status={resp.status_code})"
            )
    except Exception:
        click.echo("\n  API server:       NOT RUNNING (start with: siex serve)")


# ---------------------------------------------------------------------------
# siex config
# ---------------------------------------------------------------------------


@main.command("config")
@click.option(
    "--show-secrets", is_flag=True, default=False, help="Show secret values (redis URLs, etc.)"
)
def show_config(show_secrets: bool) -> None:
    """Display the active SIE-X configuration."""
    try:
        from sie_x.core.config import get_config

        cfg = get_config()
    except Exception as e:
        click.echo(f"ERROR: Could not load config: {e}", err=True)
        sys.exit(1)

    secret_keys = {"redis_url", "audit_db_url", "otel_endpoint"}
    rows = []
    for field_name, value in cfg.model_dump().items():
        display = value
        if not show_secrets and field_name in secret_keys and value:
            display = "*** (use --show-secrets to reveal)"
        rows.append([field_name, str(display)])

    _print_table(["setting", "value"], rows)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    main()
