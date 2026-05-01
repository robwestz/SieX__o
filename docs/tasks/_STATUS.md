# Task Status Board

The orchestrator (Opus) updates this file after each evaluation round. Each row reflects the latest known state of a task. `Round` is the number of impl→eval cycles completed. A task moves to `done` only when the evaluator confirms every item in its acceptance rubric and all applicable `_QUALITY_BAR.md` boxes are ticked.

| ID | Title | Status | Round | Last update | Notes |
|---|---|---|---|---|---|
| T01 | POST /api/ingest_path — server-side file path | pending | - | 2026-05-01 | |
| T02 | POST /api/ingest_files — multipart upload | pending | - | 2026-05-01 | |
| T03 | POST /api/ingest_directory — walk a directory with excludes | pending | - | 2026-05-01 | |
| T04 | POST /api/ingest_zip — unpack and ingest | pending | - | 2026-05-01 | |
| T05 | POST /api/ingest_url — fetch and ingest | pending | - | 2026-05-01 | |
| T06 | FAISS embeddings index built from graph nodes | pending | - | 2026-05-01 | |
| T07 | GET /api/similar/{node_id} — k-NN over embeddings | pending | - | 2026-05-01 | |
| T08 | GET /api/query/semantic — embedding-based search | pending | - | 2026-05-01 | |
| T09 | GET /api/communities — Leiden clusters | pending | - | 2026-05-01 | |
| T10 | GET /api/path?from=&to= — shortest path | pending | - | 2026-05-01 | |
| T11 | POST /api/graph/clear — wipe graph atomically | pending | - | 2026-05-01 | |
| T12 | GET /api/graph/stats — counts and percentiles | pending | - | 2026-05-01 | |
| T13 | GET /api/graph/export?format= — GraphML/Cytoscape JSON | pending | - | 2026-05-01 | |
| T14 | API-key middleware — env-configured Bearer token | pending | - | 2026-05-01 | |
| T15 | Per-IP rate-limit middleware | pending | - | 2026-05-01 | |
| T16 | Security headers (CSP, X-Frame-Options, etc.) | pending | - | 2026-05-01 | |
| T17 | Structured JSON logging middleware | pending | - | 2026-05-01 | |
| T18 | GET /metrics — Prometheus exposition | pending | - | 2026-05-01 | |
| T19 | UI: drag-and-drop file upload | pending | - | 2026-05-01 | |
| T20 | UI: graph visualization (cytoscape.js inline) | pending | - | 2026-05-01 | |
| T21 | UI: reset/clear-graph button | pending | - | 2026-05-01 | |
| T22 | Plugin API: post-process query results | done | 3 | 2026-05-01 | r3 final PASS, 23 tests, plugin example + thread-safety docs |
| T23 | Example plugin: summarize top-N hits | pending | - | 2026-05-01 | |
| T24 | Dockerfile + docker-compose.yml | done | 3 | 2026-05-01 | r3 final PASS, 27 tests, layer-cache fix + log driver |
| T25 | Pre-commit hooks (ruff format + check) | done | 2 | 2026-05-01 | r2 final PASS, 16 tests, 10 hooks, CI parity |
| T26 | CONTRIBUTING.md + CODE_OF_CONDUCT.md | done | 3 | 2026-05-01 | r3 final PASS, 9 tests, agent task-spec process documented |
| T27 | CHANGELOG.md (Keep-a-Changelog format) | done | 3 | 2026-05-01 | r3 final PASS, 13/13 tests, all 6 KaC subsections |
| T28 | Release script (git tag + dist build) | pending | - | 2026-05-01 | |
| T29 | Live uvicorn E2E test (real server, real curl) | pending | - | 2026-05-01 | |
| T30 | Property-based tests + benchmarks for engine | pending | - | 2026-05-01 | |
