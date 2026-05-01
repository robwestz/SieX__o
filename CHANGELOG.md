# Changelog

<!-- Keep-a-Changelog 1.0.0 format: https://keepachangelog.com/en/1.0.0/
     Add new entries under ## Unreleased using the sub-sections below.
     On release: rename Unreleased to ## [X.Y.Z] — YYYY-MM-DD, add a new empty Unreleased block,
     and add a footer reference link [X.Y.Z]: <github-release-url> at the bottom of this file. -->

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Unreleased

### Added

### Changed

### Deprecated

### Removed

### Fixed

### Security

## [0.2.0] — 2026-05-01

### Added

- `pyproject.toml` version bumped to `0.2.0`; package renamed to `siex` with optional extras `graph`, `extract`, `api`, `dev`.
- Agent harness v2: `.harness/enforcement.yml` with 6 mechanical checks and rich violation messages for AI contributors.
- 30-task quality pipeline under `docs/tasks/` covering auth, rate-limiting, CSP, FAISS integration, and release automation.
- Unified `tests/` suite (13 passing tests) covering knowledge-graph engine, REST API, and graph optimizer.
- `CHANGELOG.md` (this file) tracking all changes from v0.1.0 forward.

### Changed

- Package structure consolidated: `sie_x_graphify/` is the single importable distribution package; all other top-level directories are internal.

### Fixed

## [0.1.0] — 2026-05-01

### Added

- Initial knowledge-graph wrapper (`sie_x_graphify/`) as a thin, atomic merge-on-write layer over the vendored `graphify-5/` engine; graph state persisted to `graphify-out/graph.json`.
- Semantic keyword extraction engine (`core/engine.py`) with sentence-transformer embeddings, FAISS index, and spaCy NLP pipeline; exposes a stable `typing.Protocol` contract in `core/contracts.py`.
- REST API surface (`api/routes.py`, `api/minimal_server.py`) built on FastAPI, including middleware, JWT-based auth, A/B-test routes, and audit routes.
- Domain transformer registry (`transformers/`) with a base class and loader; transformers for SEO, medical, legal, financial, and readability domains integrated at load time.
- Python client SDK (`sdk/python/`) and CLI entry-point (`cli.py`, `__main__.py`) providing a programmatic and command-line interface to the extraction and graph APIs.
- Multilingual extraction support (`multilingual/`, `cross_lingual/`) covering 100+ languages via language detection and cross-lingual attribution.
- Observability stack: structured logging, Prometheus metrics (`monitoring/metrics.py`), distributed tracing (`monitoring/observability.py`), and audit-lineage tracking (`audit/lineage.py`).
- Document chunker (`chunking/chunker.py`), in-memory and Redis cache layer (`cache/`), and health validators (`health/validators.py`) for operational readiness.
- Agent harness (`.harness/domains.yml`, `.harness/principles.yml`, `.harness/enforcement.yml`) establishing domain map and enforcement rules for all contributing agents.

### Changed

### Fixed

---

[Keep a Changelog]: https://keepachangelog.com/en/1.0.0/
[Semantic Versioning]: https://semver.org/spec/v2.0.0.html
[0.2.0]: https://github.com/robwestz/SieX__o/releases/tag/v0.2.0
[0.1.0]: https://github.com/robwestz/SieX__o/releases/tag/v0.1.0
