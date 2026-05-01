# SiE-X

> **Semantic Intelligence Engine X** — extract meaning from any code or document, build a knowledge graph, ask questions.

![python](https://img.shields.io/badge/python-3.11%2B-blue) ![license](https://img.shields.io/badge/license-MIT-green) ![tests](https://img.shields.io/badge/tests-13%20passing-brightgreen) ![harness](https://img.shields.io/badge/harness-level%202-blueviolet) ![status](https://img.shields.io/badge/v0.1-MVP%20live-success)

SiE-X turns text and source files into a queryable knowledge graph. Drop in a Python file, a Go service, a markdown doc, or a PDF — the engine extracts symbols and structure via [graphify-5](graphify-5/) (tree-sitter, ~36 languages), persists them as a single atomic `graph.json`, and exposes search over the result through both a REST API and a zero-build web UI.

```
┌──────────────┐     ┌─────────────────┐     ┌────────────┐
│  text/code   │ ──► │  ingest_text /  │ ──► │ graph.json │
│              │     │  ingest_file    │     │  (canon)   │
└──────────────┘     └─────────────────┘     └─────┬──────┘
                                                   │
                                          ┌────────┴────────┐
                                          ▼                 ▼
                                   ┌────────────┐   ┌──────────────┐
                                   │  REST API  │   │   Web UI     │
                                   │ (FastAPI)  │   │ (vanilla JS) │
                                   └────────────┘   └──────────────┘
```

---

## Quick start

```bash
pip install -e ".[dev,api,graph]"
siex-serve                     # → http://127.0.0.1:8000/
```

Drop code in the **Ingest** card, query a function name in the **Query** card, see the live graph stats. Or hit the API directly:

```bash
curl -X POST http://127.0.0.1:8000/api/ingest \
     -H "Content-Type: application/json" \
     -d '{"text": "def hello(): pass", "source_name": "demo.py"}'
```

---

## What's where

| Path | Role |
|---|---|
| [`sie_x_graphify/`](sie_x_graphify/) | Knowledge-graph engine + REST API + main app |
| [`core/`](core/) · [`api/`](api/) · [`transformers/`](transformers/) · [`multilingual/`](multilingual/) | Original SiE-X semantic-extraction engine (Pydantic contracts, FAISS, spaCy, transformers) |
| [`adapters/`](adapters/) · [`sdk/`](sdk/) | Output writers and Python client |
| [`static/index.html`](static/index.html) | Single-file web UI — no build, no CDN |
| [`graphify-5/`](graphify-5/) | Vendored upstream — **read-only**, never edited |
| [`tests/`](tests/) | Green test suite (engine, API, optimizer) |
| [`docs/`](docs/) | Design docs, exec plans, references, 30 task specs |
| [`.harness/`](.harness/) | Machine-readable domain map, principles, enforcement rules |
| [`AGENTS.md`](AGENTS.md) · [`ARCHITECTURE.md`](ARCHITECTURE.md) | Routing table for AI agents · domain map |
| [`CHANGELOG.md`](CHANGELOG.md) | Full version history (Keep-a-Changelog 1.0.0) |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Dev setup, branch workflow, PR checklist, quality bar |
| [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) | Contributor Covenant v2.1 — community standards |

---

## Why this is an agent-first repo

Every change — by humans or agents — passes through the same gates encoded in [`.harness/`](.harness/):

- [`domains.yml`](.harness/domains.yml) — vertical-slice domain map (knowledge-graph, semantic-extraction, REST API, transformers, …)
- [`principles.yml`](.harness/principles.yml) — 5 opinionated rules (vendored read-only, graph.json is source-of-record, forward-only deps, TDD discipline, `inaktuella/` frozen)
- [`enforcement.yml`](.harness/enforcement.yml) — 6 mechanical checks with rich agent-readable violation messages
- [`docs/tasks/_QUALITY_BAR.md`](docs/tasks/_QUALITY_BAR.md) — universal "premium" acceptance bar for every new feature

Multi-agent loops use isolated git worktrees, objective acceptance rubrics, and at least two evaluator-driven feedback rounds. See [`docs/exec-plans/active/v0.1-review.md`](docs/exec-plans/active/v0.1-review.md) for what an automated quality review looks like in this repo.

---

## Status

| | |
|---|---|
| Engine | ✅ ingest_file, ingest_text, query — green |
| REST API | ✅ /healthz · /api/ingest · /api/query · /api/graph |
| Web UI | ✅ ingest / query / graph snapshot, no build |
| Tests | ✅ 13/13 passing in <3s |
| Lint | ✅ ruff clean |
| Live uvicorn | ✅ verified end-to-end |
| FAISS / embeddings | 🟡 deferred to v0.2 (heavy deps) |
| Auth, rate-limit, CSP | 🟡 in 30-task pipeline (`docs/tasks/`) |

Current state in [`docs/exec-plans/active/progress.md`](docs/exec-plans/active/progress.md).

---

## License

MIT for the root project. `graphify-5/` retains its own upstream license — see [`graphify-5/LICENSE`](graphify-5/LICENSE).
