# Premium quality bar — applies to every task

This file is the universal acceptance gate. Every task in `docs/tasks/T*.md` inherits these rules.
Evaluators **must** check each item that applies to the task's scope. Implementers **must**
treat any unchecked item as a blocker — not a future improvement.

## Code

- [ ] Pydantic v2 on every external I/O boundary (HTTP body, query params, file inputs).
- [ ] Type hints on every public function/method signature (including return type).
- [ ] No bare `except`. No `except Exception` without `logging.exception(...)` and re-raise or domain-mapped error.
- [ ] No bare `print(...)` calls. Use `logging.getLogger(__name__)` for diagnostics.
- [ ] No `Any` in business logic — only at I/O edges (parsing untrusted JSON etc.).
- [ ] No new module on top-level Python sys.path bypass tricks. Use packages.
- [ ] Imports follow forward-only deps (see `ARCHITECTURE.md` §Layer rules).
- [ ] Public symbols have docstrings (one paragraph minimum, including args + returns + raises).

## Tests

- [ ] Every public function has at least one unit test in `tests/`.
- [ ] Test coverage on touched files >= 80% (run `pytest --cov`).
- [ ] At least one failure-path test for any function that can raise (validation, IO, network).
- [ ] No tests added under `tests copy/` (legacy mirror — frozen).
- [ ] All tests pass: `python -m pytest tests/ -q`.
- [ ] No flaky/timing-based tests. Use deterministic fixtures.

## API tasks specifically

- [ ] Request and response bodies are Pydantic v2 models (not raw dicts).
- [ ] HTTP status codes match REST semantics (4xx for client error, 5xx only for true server bugs).
- [ ] Error responses follow `{"error": str, "detail": object | null}` schema.
- [ ] Endpoints documented via FastAPI docstring (auto-OpenAPI).
- [ ] No endpoint accepts unbounded input (max body size, max-results cap, max-text-length).

## Security

- [ ] User input never reaches `os.path`, `subprocess`, or filesystem writes without explicit sanitization.
- [ ] No secrets in code, logs, or commit messages.
- [ ] Path-traversal-resistant (no `..`, no absolute paths from user input, no symlink follow).
- [ ] No new HTML rendering uses `innerHTML` with untrusted data — `.textContent` or escape.

## Observability

- [ ] Structured logging where it matters (request entry, slow path, error). Format: JSON-shaped via `logging.getLogger`.
- [ ] No silent failures. Every caught exception logs at >= WARNING.

## Lint & format

- [ ] `ruff check .` clean.
- [ ] `ruff format --check .` clean (or formatted).

## Docs

- [ ] README updated if a new endpoint or CLI command was added.
- [ ] CHANGELOG entry under `## Unreleased` (or noted as "no changelog impact" if pure refactor).
- [ ] If a new pattern was introduced, a 1-paragraph note in `docs/design-docs/`.

## Architecture & harness

- [ ] No edits to `graphify-5/`. No edits to `inaktuella/`.
- [ ] No new file in `tests copy/`.
- [ ] No back-imports across the layer order in `ARCHITECTURE.md`.
- [ ] If the task adds a domain or principle, `.harness/domains.yml` or `.harness/principles.yml` updated to match.

## Done means done

- [ ] The task's `acceptance_rubric` section in its T*.md is **fully** satisfied — every line.
- [ ] No commented-out code, no `# TODO` left behind without an issue link.
- [ ] No half-finished features. If the slice can't be completed cleanly, the task is split, not partially shipped.

## What "premium kommersiell" means here

A user (technical or not) installing this commercially must encounter:
- No 500-errors on reasonable inputs.
- Predictable error messages they can act on.
- Logs an ops engineer can grep.
- API responses that hold their schema across versions (no drift).
- Code a new engineer can read and extend without archaeology.

If any of those would fail for *your* slice, the slice is not done.
