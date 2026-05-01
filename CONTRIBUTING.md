# Contributing to SiE-X

Thank you for your interest in contributing to **SiE-X** (Semantic Intelligence Engine X).
This guide covers everything you need to go from zero to a merged pull request.

---

## Prerequisites

- Python 3.11 or later
- Git
- (Optional) Docker — for full integration tests

---

## Development setup

```bash
# 1. Fork and clone
git clone https://github.com/robwestz/SieX__o.git
cd SieX__o

# 2. Install in editable mode with dev extras
pip install -e ".[dev,api,graph]"

# 3. Install pre-commit hooks (runs ruff + hygiene checks on every git commit)
pre-commit install

# 4. Verify the environment
pytest tests/ -q
ruff check .
```

If you need the heavy ML stack (torch, FAISS, sentence-transformers):

```bash
pip install -e ".[extract]"
```

For the REST API layer:

```bash
pip install -e ".[api]"
```

---

## Running tests

```bash
# Full suite — must be green before opening a PR
pytest tests/ -q

# Single file
pytest tests/test_engine.py -v

# With coverage (aim for >= 80 % on touched files)
pytest tests/ --cov
```

All tests live in `tests/`. Do **not** add tests to `tests copy/` (legacy — frozen).

---

## Linting and formatting

```bash
ruff check .          # must exit 0
ruff format .         # auto-formats
ruff format --check . # CI check (no writes)
```

Configuration lives in `pyproject.toml` (`[tool.ruff]`).

---

## Branch naming

| Type | Pattern | Example |
|------|---------|---------|
| New feature | `feat/<slug>` | `feat/multilingual-export` |
| Bug fix | `fix/<slug>` | `fix/graph-merge-race` |
| Chore / infra | `chore/<slug>` | `chore/update-deps` |
| Documentation | `docs/<slug>` | `docs/api-reference` |

Branches are cut from `main`. Never commit directly to `main` or `master`.

---

## Commit message style

```
<type>(<scope>): <short imperative summary>

<optional body — why, not what>

Signed-off-by: Your Name <you@example.com>
```

Examples:

```
feat(multilingual): add Arabic RTL normalisation pass
fix(graph): prevent duplicate node IDs on concurrent merge
chore(deps): bump ruff to 0.5
```

Types: `feat`, `fix`, `chore`, `docs`, `test`, `refactor`, `perf`.

Add a `Signed-off-by` line to certify you wrote the change or have the right to
submit it under the MIT licence (Developer Certificate of Origin).

---

## Pull request checklist

Before requesting review, confirm every item below:

- [ ] `pytest tests/ -q` exits 0 (all tests green).
- [ ] `ruff check .` exits 0 (no lint errors).
- [ ] New public functions have type hints and docstrings.
- [ ] New behaviour has at least one unit test; failure paths are tested.
- [ ] No bare `except` blocks; caught exceptions are logged at `WARNING` or above.
- [ ] No `print()` calls — use `logging.getLogger(__name__)`.
- [ ] No secrets, credentials, or API keys in code or commit messages.
- [ ] `graphify-5/` and `inaktuella/` are untouched (read-only / frozen).
- [ ] If you added an endpoint or CLI command, `README.md` is updated.
- [ ] If you introduced a new architectural pattern, a note was added to `docs/design-docs/`.
- [ ] Every box in [`docs/tasks/_QUALITY_BAR.md`](docs/tasks/_QUALITY_BAR.md) that applies to your change is satisfied.

---

## Project structure rules

This is an **agent-first** repo. Read [`AGENTS.md`](AGENTS.md) before making any
structural change. Agent-driven contributions (Claude, Codex, Devin, etc.) are
scoped through task specs in `docs/tasks/T*.md` — each spec defines DoD, acceptance
rubric, and an eval-feedback log (`### r1 impl notes`, `### r1 eval`, …). If you are
an AI agent: read your assigned `T*.md`, implement, then append an `### rN impl notes`
entry before marking the task done. Key rules:

- Layer order: `types → config → repo → service → runtime → ui`. No back-imports.
- `graphify-5/` is a vendored dep — **read-only**. Patch in `sie_x_graphify/`.
- `graph.json` is the system of record for the knowledge graph.
- TDD: write the failing test first, then the implementation.

Full domain boundaries are in [`ARCHITECTURE.md`](ARCHITECTURE.md).

---

## Getting help

- Open a GitHub Discussion for design questions.
- Open an Issue for bugs.
- Tag `@robwestz` for architecture decisions.
- Do not invent answers to architectural questions — leave a
  `# TODO(robin): merge decision` comment and document the question in
  `docs/exec-plans/active/progress.md`.

---

## Code of Conduct

All contributors are expected to follow our
[Code of Conduct](CODE_OF_CONDUCT.md). Please read it before participating.

---

## Licence

By contributing you agree that your contributions will be licensed under the
**MIT Licence** (see `LICENSE` or `pyproject.toml`).
