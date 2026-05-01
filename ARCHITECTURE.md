# Architecture — SiE-X

This document is the domain map. It tells agents where new code goes, what
depends on what, and which directories are vendored or being deprecated.

The map is generated from the actual workspace as of 2026-04-29. Drift
between this doc and `.harness/domains.yml` is a bug — fix both together.

## Top-level layout

```
C:\Virtuell hd\SiE_Xo\
├── sie_x_graphify/      # NEW knowledge-graph wrapper (Phase 2 first-commit)
├── core/                # original SiE-X semantic engine
├── api/                 # REST surface (FastAPI)
├── transformers/        # domain transformers
├── adapters/            # output writers
├── multilingual/        # 100+ language extraction
├── cross_lingual/       # attribution across languages
├── federated/           # federated learning (scaffold)
├── automl/              # AutoML optimizer (scaffold)
├── training/            # active learning (scaffold)
├── monitoring/          # metrics + observability
├── audit/               # lineage tracking
├── cache/               # in-memory + redis cache
├── chunking/            # document chunker
├── streaming/           # streaming pipeline (scaffold)
├── testing/             # A/B test framework
├── sdk/python/          # Python client SDK
├── explainability/      # XAI utilities (scaffold)
├── orchestration/       # langchain integration (scaffold)
├── plugins/             # plugin system (scaffold)
├── export/              # export formats (scaffold)
├── health/              # health validators
├── agents/              # (empty placeholder)
├── graph/               # (legacy — see Conflicts below)
├── tests/               # GREEN tests (the only authoritative test dir)
├── tests copy/          # legacy test mirror — DO NOT EXTEND
├── inaktuella/          # marked for deletion ("obsolete" in Swedish)
├── graphify-5/          # vendored — READ-ONLY
├── docs/                # design docs, exec plans, references
├── .harness/            # machine-readable harness specs
├── .archive/            # historical removed code
└── SiE_Xo/              # empty namespace placeholder (kept for git history)
```

## Domains

A domain is a vertical slice through types → service → runtime → ui that owns
one coherent business concept. Layers, infrastructure, and cross-cutting
concerns are not domains.

### Active domains

| Domain | Owns | Status |
|---|---|---|
| **knowledge-graph** | `sie_x_graphify/`, depends on `graphify-5/` | GREEN, 92 LOC, 2 tests |
| **semantic-extraction** | `core/` (engine, simple_engine, extractors, language_detector, models, contracts, pipeline, registry, config, streaming, resilience, utils) | SUBSTANTIAL, no tests in `tests/` yet |
| **transformers** | `transformers/` | PARTIAL — `base.py`, `loader.py`, `readability_transformer.py` exist; `seo/legal/medical/financial/creative` only as `.pyc` (source missing — restore or remove) |
| **adapters** | `adapters/` (base, writer, content_writer) | SUBSTANTIAL |
| **rest-api** | `api/` | SUBSTANTIAL — routes, middleware, auth, minimal_server, ab_routes, audit_routes |
| **multilingual** | `multilingual/`, `cross_lingual/` | PARTIAL |
| **sdk** | `sdk/python/`, `cli.py`, `runner.py`, `__main__.py` | PARTIAL |

### Scaffold domains (planned, not built)

| Domain | Where | Bring in only when product decision lands |
|---|---|---|
| **federated-learning** | `federated/` | needs target use case |
| **automl** | `automl/`, `training/` | scaffold only |
| **explainability** | `explainability/` | scaffold only |
| **orchestration** | `orchestration/` | langchain integration sketch |
| **plugins** | `plugins/`, `agents/` | empty placeholders |
| **export** | `export/` | scaffold |
| **streaming** | `streaming/` | Kafka not wired |
| **ab-testing** | `testing/`, `api/ab_routes.py` | partial |

### Cross-cutting concerns

These are not domains. They enter via **Providers**, not direct cross-domain imports.

| Concern | Where |
|---|---|
| **observability** | `monitoring/metrics.py`, `monitoring/observability.py`, `audit/lineage.py`, `health/validators.py` |
| **cache** | `cache/manager.py`, `cache/redis_cache.py` |
| **chunking** | `chunking/chunker.py` |

## Layer rules

Within each domain, code is organized in layers. **Dependencies flow forward only.**

```
types (models, contracts, schemas)
  ↓
config (settings, env)
  ↓
repo (persistence, file/db access)
  ↓
service (business logic)
  ↓
runtime (process orchestration, async, pipelines)
  ↓
ui (api, cli, sdk surfaces)
```

A `types` module never imports from `service`. A `service` never imports from `ui`.

Cross-cutting concerns (observability, cache, auth) enter through a single explicit
**Providers** interface — usually `core/contracts.py` (already implemented as
`typing.Protocol` with `@runtime_checkable`).

## Conflict points (need merge decision)

Two engines were brought together. The following pairs need Robin's call before
agents pick one:

1. **`sie_x_graphify/core/semantic_engine.py` vs `core/engine.py`**
   The first is a ~700-line demo scaffold from the integration sketch.
   The second is the real SiE-X v3.0 engine importing torch/faiss/spacy/sentence-transformers.
   **Recommendation:** delete `sie_x_graphify/core/semantic_engine.py`, have
   `sie_x_graphify` depend on `core/engine.py` instead.

2. **`sie_x_graphify/api/fastapi_server.py` vs `api/routes.py` + `api/minimal_server.py`**
   Two HTTP layers. **Recommendation:** keep root `api/`, retire scaffold.

3. **`sie_x_graphify/api/unified_client.py` vs `sdk/python/sie_x_sdk.py`**
   Two client SDKs. **Recommendation:** keep `sdk/python/`, fold any
   knowledge-graph helpers into a new `sdk/python/graph_client.py`.

4. **Root `graph/` directory vs `sie_x_graphify/`**
   Both name themselves "graph". Audit (2026-04-30,
   `docs/design-docs/graph-directory-audit.md`) corrected an earlier
   assumption: `graph/__init__.py` is NOT empty — it contains the only
   definition of `GraphOptimizer`, which `core/engine.py:27` actively
   imports as `from ..graph import GraphOptimizer`. Deleting `graph/`
   today would break startup.
   **Recommendation:** (a) move `GraphOptimizer` into `sie_x_graphify/`
   under a clear name, (b) repoint `core/engine.py:27`, (c) verify imports
   resolve, (d) only then delete `graph/`. Migration-first, deletion-second.

## graphify-5/ — vendored, read-only

`graphify-5/` is a snapshot of the upstream graphify open-source project. It has
its own `AGENTS.md`, `ARCHITECTURE.md`, `pyproject.toml`, test suite, and license.
**Never edit files inside `graphify-5/`.** If a change is needed:

1. Open an upstream issue.
2. Patch the wrapper in `sie_x_graphify/`.
3. Document the workaround in `docs/references/INTEGRATION_INTERFACE.md`.

## What goes where (cheat-sheet)

| If you're adding… | Put it in… |
|---|---|
| A new keyword extraction algorithm | `core/extractors.py` (or new `core/extractors/<name>.py` if growing) |
| A new domain transformer (e.g. patent-law) | `transformers/<name>_transformer.py` (subclass `transformers/base.py`) |
| A new graph-traversal query | `sie_x_graphify/core/knowledge_graph.py` |
| A new REST endpoint | `api/routes.py` (or new `api/<feature>_routes.py`) |
| A new output writer (e.g. PDF) | `adapters/<name>.py` |
| A new client method | `sdk/python/client.py` |
| A new test | `tests/test_<thing>.py` (NOT `tests copy/`) |
| A new architecture decision | `docs/design-docs/<name>.md` |
| A new exec plan | `docs/exec-plans/active/<plan>.md` |

## See also

- [`.harness/domains.yml`](.harness/domains.yml) — machine-readable version of this map
- [`.harness/principles.yml`](.harness/principles.yml) — opinionated rules
- [`.harness/enforcement.yml`](.harness/enforcement.yml) — mechanical checks
- [`docs/references/INTEGRATION_INTERFACE.md`](docs/references/INTEGRATION_INTERFACE.md) — the integration contract
