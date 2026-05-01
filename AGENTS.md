# AGENTS.md — SiE-X workspace

This is the routing table for AI agents (Claude, Codex, Devin, Kimi, Cursor, Copilot).
Read this first. Everything below ~80 lines is a pointer, not content.

## What this repo is

SiE-X = a Python semantic intelligence engine being integrated with the
GraphifyLabs knowledge-graph engine (`graphify-5/`). Two engines, one repo,
one product surface. See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the domain map.

## Non-negotiable rules

1. **`graphify-5/` is read-only.** It is a vendored upstream open-source dep.
   Never edit files under `graphify-5/`. If a fix is needed there, open an
   upstream issue and patch in our wrapper layer (`sie_x_graphify/`).
2. **`graph.json` is the system of record** for the knowledge graph. Embeddings
   and indexes (FAISS etc.) are derived data — rebuilt from `graph.json`,
   never written to independently. See `docs/references/INTEGRATION_INTERFACE.md`.
3. **Forward-only dependencies.** Layers flow: `types → config → repo → service → runtime → ui`.
   No back-imports. Cross-cutting concerns enter through Providers, not direct imports.
   See [`ARCHITECTURE.md`](ARCHITECTURE.md#layer-rules).
4. **TDD discipline.** Red → Green → Refactor. Write the failing test first.
   No untested production code lands on master. Tests live in `tests/`, not
   `tests copy/` (the latter is legacy — do not extend it).
5. **Don't touch `inaktuella/`** ("obsolete" in Swedish). Marked for deletion
   pending Robin's review.

## How to work in this repo

| Task | Command |
|---|---|
| Install dev deps | `pip install -e ".[dev,graph]"` |
| Install git hooks | `pre-commit install` (run once after cloning) |
| Run tests | `pytest tests/test_engine.py -v` |
| Lint | `ruff check .` |
| Format | `ruff format .` |
| Update knowledge graph | `graphify update .` (after substantial code changes) |

The full test gate runs in CI — see `.github/workflows/ci.yml`.

## Where to look for what

| You need… | Read |
|---|---|
| Domain boundaries, what depends on what | [`ARCHITECTURE.md`](ARCHITECTURE.md) |
| Principles, mechanical rules, enforcement | [`.harness/principles.yml`](.harness/principles.yml), [`.harness/enforcement.yml`](.harness/enforcement.yml) |
| Domain spec (machine-readable) | [`.harness/domains.yml`](.harness/domains.yml) |
| Current state, what just shipped | [`docs/exec-plans/active/progress.md`](docs/exec-plans/active/progress.md) |
| Integration contract (graph + extract pipeline) | [`docs/references/INTEGRATION_INTERFACE.md`](docs/references/INTEGRATION_INTERFACE.md) |
| Phased plan, open questions | [`docs/exec-plans/active/task_plan.md`](docs/exec-plans/active/task_plan.md) |
| graphify-5's own agent rules | [`graphify-5/AGENTS.md`](graphify-5/AGENTS.md) |
| Plugin API (query post-processing) | [`sie_x_graphify/plugins/`](sie_x_graphify/plugins/) — see `PluginRegistry` docstring for a minimal example |

## Open architectural questions

Tracked in [`docs/exec-plans/active/task_plan.md`](docs/exec-plans/active/task_plan.md).
Don't invent answers — ask Robin or escalate via `MERGE_REPORT.md`-style notes.

## Verifying your work

Before saying you're done:

1. `pytest tests/` — must pass.
2. `ruff check .` — must pass.
3. The change you made is reflected in `progress.md` if it shipped a feature.
4. If you touched `.harness/*.yml`, re-read the corresponding doc in
   `docs/design-docs/` to make sure the spec and the prose stay in sync.

## When in doubt

Ask. Don't invent architecture. Don't pick between two contracts silently —
leave a `# TODO(robin): merge decision` comment with both options visible and
write the question in `docs/exec-plans/active/progress.md`.
