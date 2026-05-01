---
name: sie-x
description: >
  Semantic intelligence engine for Python — primary mission: powers BACOWR, a bulk
  backlink-article workflow (constraints, keywords, audit). Also: keyword/graph
  extraction from text, compliance audit trail, A/B extraction configs,
  cross-lingual attribution, telemetry, composable pipelines, typed config.
  Not: a generic "SEO SaaS" as the product definition; SEO bridge logic is one
  vertical among several (some archived). Do NOT use for: general LLM chat,
  RAG-only stacks (see langchain_integration.py separately), training/fine-tuning
  as shipped, federated learning.
author: Robin Westerlund
version: 3.0.0
---

# SIE-X — Semantic Intelligence Engine

**Produktidentitet:** SIE-X är **motorn** bakom **BACOWR** — för närvarande den tyngsta satsningen: bulk-backlinkartiklar med semantiska constraints, spårbarhet och kvalitetsgrindar (`BACOWR_System_Specification.md`). SEO-relaterad grafik (bryggor, kluster, kopplingar mellan entiteter) är en **förmåga i motorn**, inte vad hela plattformen "är" som produkt.

Post-rescue platform (2026-04-15): dead-weight archived, broken loader fixed, 4 isolated modules elevated to first-class wired capabilities. v3.0.0 adds: composable Pipeline, typed config, Protocol contracts, ServiceRegistry, adapter pattern, Click CLI, Docker deployment.

---

## What this engine does

| Capability | Module | Status | Entry point |
|---|---|---|---|
| Keyword extraction — CPU, lightweight | `core/simple_engine.py` | PRODUCTION | `SimpleSemanticEngine.extract()` |
| Keyword extraction — GPU, async, FAISS | `core/engine.py` | WORKING-ISOLATED | `SemanticIntelligenceEngine.extract_async()` |
| Streaming large-document extraction | `core/streaming.py` | WORKING-ISOLATED | `StreamingExtractor.extract_stream()` |
| 11-language extraction with auto-detect | `core/language_detector.py` | PRODUCTION (API) | `MultiLangEngine` via `POST /extract/multilang` |
| Readability-oriented keyword re-rank (stdlib) | `transformers/readability_transformer.py` | PRODUCTION (library) | `TransformerLoader.register("readability", ReadabilityTransformer)` then `load("readability")` |
| SEO / Medical / Legal / Financial / Creative transformers | `.archive/2026-04-15-removed/sie_x/transformers/*.py` | **ARCHIVED** | Restore copies or re-implement; `loader.py` has **no** built-in registry entries |
| REST API (FastAPI + JWT + `/metrics` + audit + A/B routers) | `api/minimal_server.py` + `audit_routes.py` + `ab_routes.py` | PRODUCTION | `uvicorn sie_x.api.minimal_server:app` — see `FULL_SYSTEM_ARCHITECTURE.md` §6 for route table |
| BACOWR backlink adapter | `.archive/2026-04-15-removed/sie_x/integrations/bacowr_adapter.py` | **ARCHIVED** | Product rules still in `BACOWR_System_Specification.md` |
| **Cross-Lingual Attribution** (NEW) | `cross_lingual/attribution.py` | PRODUCTION | `CrossLingualAttributor.explain_cross_lingual()` |
| **Compliance Audit Trail** (NEW) | `audit/lineage.py` + `api/audit_routes.py` | PRODUCTION | `/audit/*` endpoints |
| **A/B Testing Platform** (NEW) | `testing/ab_framework.py` + `api/ab_routes.py` | PRODUCTION | `/ab/*` endpoints |
| **Production Telemetry** (NEW) | `monitoring/metrics.py` + `monitoring/observability.py` | PRODUCTION | `/metrics` + `ObservabilityManager` |
| Health validators | `health/validators.py` | PRODUCTION | `run_all()` |
| **Composable Pipeline** (NEW) | `core/pipeline.py` | PRODUCTION | `Pipeline.run_sync()` / `Pipeline.run()` |
| **Typed Config** (NEW) | `core/config.py` | PRODUCTION | `get_config()` → `SIEXConfig` |
| **Protocol Contracts** (NEW) | `core/contracts.py` | PRODUCTION | `check_compliance()`, 9 Protocols |
| **Service Registry** (NEW) | `core/registry.py` | PRODUCTION | `get_registry().auto_discover()` |
| **Adapter Pattern** (NEW) | `adapters/base.py` + `adapters/content_writer.py` | PRODUCTION | `BaseAdapter.adapt()`, `AdapterRegistry` |
| **Click CLI** (NEW) | `cli.py` | PRODUCTION | `python cli.py <command>` |
| Explainability (LIME + graph + counterfactual) | `explainability/xai.py` | WORKING-ISOLATED | `ExplainableExtractor.explain_extraction()` |
| Plugin extensibility | `plugins/system.py` | WORKING-ISOLATED | `PluginManager.discover_plugins()` |
| LangChain / LlamaIndex adapters | `orchestration/langchain_integration.py` | WORKING-ISOLATED | `SIEXEmbeddings`, `SIEXVectorStore` |
| Distributed caching (Redis + Memcached) | `cache/redis_cache.py` | PRODUCTION (auth path) | `FallbackCache` |
| AutoML hyperparameter tuning | `automl/optimizer.py` | WORKING-ISOLATED | `AutoMLOptimizer.optimize()` |

**PRODUCTION** = wired to a live code path. **WORKING-ISOLATED** = real implementation, no active consumer yet. **Deep structure + route inventory:** [`FULL_SYSTEM_ARCHITECTURE.md`](FULL_SYSTEM_ARCHITECTURE.md) (v3.0). **Historical v2.1 snapshot:** `inaktuella/FULL_SYSTEM_ARCHITECTURE_v2.1.txt`.

---

## Quick start

**Python path setup** — `sie_x` is a package under `D:/`, not `D:/sie_x/`. Add the parent to `sys.path` before importing:

```python
import sys
sys.path.insert(0, "D:/")  # or parent of sie_x package
from sie_x.core.engine import SemanticIntelligenceEngine
```

```python
# Zero ML dependencies required
from sie_x.core.simple_engine import SimpleSemanticEngine

engine = SimpleSemanticEngine()
keywords = engine.extract("Machine learning is transforming the technology industry.")
for kw in keywords:
    print(kw.text, kw.score)
```

Run the API server:
```bash
uvicorn sie_x.api.minimal_server:app --host 0.0.0.0 --port 8000
# POST /extract   {"text": "..."}   (requires Bearer token from POST /token)
```

Health check:
```python
from sie_x.health.validators import run_all
results = run_all()   # works with no engine, no ML deps
```

CLI (requires `click`, installed in requirements.txt):
```bash
python cli.py health                         # run validators, print pass/fail table
python cli.py extract "Your text here"       # extract keywords to ASCII table
python cli.py serve                          # start uvicorn API server (reads config)
python cli.py status                         # show config + dep status + API ping
python cli.py config                         # print all SIEX_ config values
python cli.py pipeline "text" --steps extract,audit
```

---

## Pipeline system

`core/pipeline.py` — chain extraction steps into a linear sequence. The shared `PipelineContext` flows through every step; errors accumulate in `context.errors` without aborting the run.

```python
from sie_x.core.simple_engine import SimpleSemanticEngine
from sie_x.core.pipeline import Pipeline, ExtractStep, TransformStep, ExportStep

result = (
    Pipeline("seo-pipeline")
    .add_step(ExtractStep(engine, top_k=20))
    .add_step(TransformStep(seo_transformer))   # optional
    .add_step(ExportStep())
    .run_sync("Your article text here…")
)
# result.keywords, result.timings, result.errors, result.audit_id
```

Built-in steps:

| Step | Wraps | Optional deps |
|---|---|---|
| `ExtractStep` | `SimpleSemanticEngine` or `SemanticIntelligenceEngine` | spacy, sentence-transformers |
| `TransformStep` | Any `BaseTransformer` | none (transformer itself may need deps) |
| `ExplainStep` | `ExplainableExtractor` | shap, lime |
| `AuditStep` | `AuditManager` | sqlalchemy, aiosqlite |
| `TelemetryStep` | Prometheus counters | prometheus_client |
| `ExportStep` | Serialises keywords to `context.metadata["export"]` | none |

Add a custom step: subclass `PipelineStep`, implement `async execute(context) -> context`. Never raise — append to `context.errors` on failure and return context.

`run()` for async contexts, `run_sync()` for scripts. `pipeline.describe()` prints step names and validation status.

---

## Configuration

`core/config.py` — typed, env-driven config with `.env` file support. All fields are prefixed `SIEX_`.

```python
from sie_x.core.config import get_config
cfg = get_config()   # cached singleton
print(cfg.engine_mode)   # "BALANCED"
print(cfg.api_port)      # 8000
```

Key config fields:

| Field | Default | Description |
|---|---|---|
| `engine_mode` | `BALANCED` | FAST / BALANCED / ADVANCED / ULTRA |
| `default_top_k` | `10` | Max keywords per extraction call |
| `min_confidence` | `0.3` | Minimum confidence to keep a keyword |
| `api_host` | `0.0.0.0` | Uvicorn bind host |
| `api_port` | `8000` | Uvicorn bind port |
| `audit_enabled` | `False` | Master switch for audit trail |
| `audit_db_url` | `sqlite+aiosqlite:///./siex_audit.db` | SQLAlchemy async URL |
| `telemetry_enabled` | `False` | Master switch for OTel tracing |
| `ab_testing_enabled` | `False` | Master switch for A/B framework |
| `cache_backend` | `memory` | `memory` / `redis` / `memcached` |

`.env` loaded automatically (pydantic-settings in `requirements.txt`). Override via env: `SIEX_ENGINE_MODE=FAST`, `SIEX_API_PORT=9000`. Call `reset_config()` in tests.

---

## Extension contracts

`core/contracts.py` — 9 `@runtime_checkable` Protocol classes covering every pluggable interface in the platform. Use `check_compliance()` to verify a class before wiring it in.

```python
from sie_x.core.contracts import check_compliance, ExtractorProtocol

ok, missing = check_compliance(MyEngine, ExtractorProtocol)
# ok=True, missing=[]  →  safe to register
# ok=False, missing=["extract_async"]  →  add the missing method
```

Protocol inventory:

| Protocol | Required members | Satisfied by |
|---|---|---|
| `ExtractorProtocol` | `extract()`, `extract_async()` | `SimpleSemanticEngine` (partial), `SemanticIntelligenceEngine` |
| `TransformerProtocol` | `inject()`, `transform_extraction()`, `get_domain()` | all `BaseTransformer` subclasses |
| `CacheProtocol` | `get()`, `set()`, `delete()`, `clear()` | `CacheManager` (partial — no `delete`) |
| `AsyncCacheProtocol` | async `get/set/delete/clear_all` | `FallbackCache`, `RedisCache` |
| `AuditProtocol` | `log_event()`, `query_audit_logs()`, `track_lineage()` | `AuditManager` |
| `MetricSinkProtocol` | `increment()`, `observe()`, `gauge()` | `MetricsCollector` (partial) |
| `ExplainerProtocol` | `explain_extraction()` | `ExplainableExtractor` |
| `ExportProtocol` | `to_json()`, `to_csv()` | `ExportManager` |
| `AdapterProtocol` | `get_domain()`, `adapt()`, `get_smart_constraints()` | all `BaseAdapter` subclasses |

`validate_existing()` checks every live SIE-X module and returns `{label: (ok, missing_methods)}`.

---

## Service registry

`core/registry.py` — singleton registry tracking all active components, with protocol-compliance checking and health probing.

```python
from sie_x.core.registry import get_registry

r = get_registry()
r.auto_discover()        # scans 11 known modules; skips missing optional deps silently
print(r.status_summary())
# SIE-X Registry — 4 components
#   extractor   SimpleSemanticEngine   [healthy]
#   cache       CacheManager           [healthy]
#   ...
```

`GET /registry/status` returns `r.to_dict()` — JSON with `registered`, `health`, `discovery_log_count`, `last_discover`. `health_check()` yields `{name, protocol, status ("healthy"|"degraded"|"unavailable"), detail}` per component. `r.register(Protocol, name, instance)` to add custom components; `reset_registry()` in tests.

---

## Adapter pattern

An **adapter** converts a completed `PipelineResult` into a domain-specific deliverable. A **transformer** reshapes the keyword list mid-pipeline; an adapter post-processes the final result for a specific consumer (LLM, API caller, export format).

Create a new vertical: subclass `BaseAdapter`, implement 3 methods, write a prompt template. Register with `AdapterRegistry.register("my-domain", MyAdapter)`.

```python
class LegalReviewAdapter(BaseAdapter):
    def get_domain(self) -> str: return "legal-review"
    def get_prompt_template_path(self): return Path(__file__).parent.parent / "prompts/legal_review.md"
    def adapt(self, result, context={}):
        return AdapterOutput(domain="legal-review", constraints={...})
```

`ContentWriterAdapter` (built-in) produces 6 constraint fields: `semantic_keywords`, `must_mention_entities`, `tone`, `structural_hints`, `source_requirements`, `length_guidance`. Call `output.to_prompt_context()` to get a prompt-injectable block. `AdapterRegistry.list_domains()` lists all registered keys.

---

## Deployment

**Docker (recommended for production):**
```bash
docker compose up           # start API + Redis (port 8000)
docker compose up siex-api  # API only (without Redis)
docker compose down -v      # stop and remove volumes
```

The compose stack wires Redis as the cache backend (`SIEX_CACHE_BACKEND=redis`) and persists the SQLite audit DB in a named volume (`siex_data`). Override any `SIEX_*` variable via `.env` in the project root.

**Requirements split:**

| File | Contains | Install |
|---|---|---|
| `requirements.txt` | Core: FastAPI, pydantic, auth, audit, A/B, CLI, structlog | `pip install -r requirements.txt` |
| `requirements-ml.txt` | ML: spacy, sentence-transformers, torch, faiss, shap, lime, observability | `pip install -r requirements-ml.txt` |

The API server and CLI run without `requirements-ml.txt`. Extraction requires at minimum `spacy` + `en_core_web_sm` model.

---

## Core modules (Level 0)

These modules are required for any extraction path.

| Module | Class | Purpose |
|---|---|---|
| `core/engine.py` | `SemanticIntelligenceEngine` | GPU, async, FAISS, PageRank, DBSCAN — 4 modes (FAST/BALANCED/ADVANCED/ULTRA) |
| `core/simple_engine.py` | `SimpleSemanticEngine` | CPU-only, sync, no FAISS — alias `SimpleExtractionEngine` |
| `core/extractors.py` | `CandidateExtractor`, `TermFilter` | NER + noun phrases + key phrases; noise filtering |
| `core/models.py` | `Keyword`, `ExtractionRequest`, `ExtractionResponse` | Pydantic models shared by API, SDK, and engine |
| `core/resilience.py` | `IntelligentRetry`, `ResourceManager`, `@resilient_operation` | Circuit breaker + exponential backoff + severity routing |
| `core/streaming.py` | `StreamingExtractor` | Async generator for large documents; 3 merge strategies: `union`/`intersection`/`weighted` |
| `core/multilang.py` | `MultiLangEngine` | 11 languages, FastText auto-detect, LRU model cache (max 5) |
| `chunking/chunker.py` | `DocumentChunker`, `SlidingWindowChunker` | Token-based chunking; sliding window uses inverse-frequency density scoring |
| `cache/manager.py` | `CacheManager` | In-process LRU (OrderedDict). Used by extraction engine |
| `cache/redis_cache.py` | `FallbackCache` | Redis → Memcached → graceful degradation. Used by auth middleware |

**`Keyword` fields** (the object returned by every extraction call):

| Field | Type | Purpose |
|---|---|---|
| `text` | `str` | The keyword text |
| `score` | `float` (0–1) | Relevance score |
| `type` | `str` | Entity type: `PERSON`, `ORG`, `LOC`, `CONCEPT`, etc. |
| `count` | `int` (≥1) | Number of occurrences in the source text |
| `confidence` | `float` (0–1) | Extraction confidence |
| `positions` | `List[Tuple[int,int]]` | Character spans `[(start, end), ...]` |
| `metadata` | `Dict[str, Any]` | Arbitrary extra data (e.g. `{"source": "title"}`) |

### Engine mode decision table

| Mode | Hardware | Use when |
|---|---|---|
| `SimpleSemanticEngine` | CPU only | Dev, testing, low-resource, quick scripts |
| `FAST` | CPU | Production, latency-sensitive, no clustering needed |
| `BALANCED` | CPU/GPU mixed | Default production — FAISS + clustering |
| `ADVANCED` | Full GPU | SVO triplets + graph optimization needed |
| `ULTRA` | Multi-GPU | Enterprise scale, cross-document analysis |

---

## Extension modules

### Cross-Lingual Attribution (NEW)

Answers: "which tokens drove the extraction decision differently across languages?"

```python
from sie_x.cross_lingual.attribution import CrossLingualAttributor

attributor = CrossLingualAttributor()
result = attributor.explain_cross_lingual(
    text="Machine learning is transforming the technology industry.",
    languages=["en", "de", "fr", "es", "zh"]
)
# result.shared_tokens   — domain-invariant concepts
# result.divergence_tokens — language-specific signals
# result.attributions[lang].token_scores — per-token SHAP values
```

- Works without ML deps (stub mode: frequency-based scoring)
- Full SHAP attributions require: `pip install shap scikit-learn sentence-transformers`
- `multilingual/engine.py` extended from 4 → 21 language configs as part of this challenge

### Compliance Audit Trail (NEW)

Every `/extract` call is automatically logged to a SQLite audit database (default: `siex_audit.db`).

```python
from sie_x.audit.lineage import get_audit_manager

# In-memory SQLite — no setup required
manager = await get_audit_manager()

# Or production Postgres:
manager = await get_audit_manager("postgresql+asyncpg://user:pass@host/db")
```

API endpoints added to `minimal_server.py`:

| Endpoint | Method | What it returns |
|---|---|---|
| `/audit/search?hash=<sha256>` | GET | Extraction record by input hash |
| `/audit/lineage/{extraction_id}` | GET | Upstream + downstream lineage graph |
| `/audit/compliance/report?standard=gdpr\|ccpa\|hipaa&days=30` | GET | Compliance summary |
| `/audit/status` | GET | Queue depth, graph node count |

Toggle: set `SIEX_AUDIT_ENABLED=false` to disable globally. Override per-request with header `X-Audit-Enabled: false`. Audit writes are always `BackgroundTask` — never block response.

Dependencies: `sqlalchemy[asyncio]`, `aiosqlite` (SQLite) or `asyncpg` (Postgres)

### A/B Testing Platform (NEW)

Deterministic variant assignment + Thompson sampling + Welch's t-test. Replaces external tools like LaunchDarkly for extraction config experiments.

```python
from sie_x.testing.ab_framework import ABTestingFramework

framework = ABTestingFramework(engine=engine)
exp_id = await framework.create_experiment(
    name="chunk_size_test",
    control_config={"max_chunk_size": 512},
    treatment_configs=[{"max_chunk_size": 1024}],
    metrics=["extraction_quality"],
    allocation_strategy="deterministic"  # or "random" or "adaptive"
)
variant = await framework.assign_variant(user_id="user_123", experiment_id=exp_id)
```

API endpoints:

| Endpoint | Method | What it does |
|---|---|---|
| `POST /ab/experiment` | POST | Create experiment |
| `GET /ab/assign/{experiment}/{user_id}` | GET | Deterministic variant assignment |
| `GET /ab/results/{experiment}` | GET | Thompson scores + t-test + Cohen's d |
| `POST /ab/record/{experiment}` | POST | Track observation |
| `DELETE /ab/experiment/{experiment}` | DELETE | Archive completed experiment |

Statistical methods: MD5 hash assignment, Beta distribution Thompson sampling, Welch's t-test, Cohen's d, 95% CI, auto-stop at p < 0.001 or 30-day limit.

Note: experiments are in-memory only — not persisted across restarts.

### Production Telemetry (NEW)

Prometheus metrics are active on every `/extract` request. OpenTelemetry tracing wraps individual extraction operations.

```python
from sie_x.monitoring.observability import ObservabilityManager

obs = ObservabilityManager()
async with obs.track_operation("extraction", mode="balanced", document_size=len(text)):
    result = await engine.extract_async(text)
```

Active Prometheus metrics (all prefixed `sie_x_`):

| Metric | Type | Labels |
|---|---|---|
| `requests_total` | Counter | endpoint, method, status |
| `request_duration_seconds` | Histogram | endpoint, method |
| `extractions_total` | Counter | mode, status |
| `extraction_duration_seconds` | Histogram | mode, document_size_category |
| `keywords_extracted_total` | Counter | — |
| `errors_total` | Counter | type |
| `active_requests` | Gauge | — |
| `active_operations` | Gauge | operation_type |
| `cache_hits_total` / `cache_misses_total` | Counter | — |

Scrape endpoint: `GET /metrics` (Prometheus-compatible ASGI mount)

OpenTelemetry: spans exported to `localhost:4317` (Jaeger/Tempo). Override by setting `OTEL_EXPORTER_OTLP_ENDPOINT`.

Optional deps: `prometheus_client` (if absent, metrics route returns 503), `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-grpc`, `structlog`

---

## Transformer system

Domain transformers **post-process** `List[Keyword]` (and may `inject()` hooks onto an engine when loaded via `TransformerLoader`). After the 2026-04-15 rescue, registration is **explicit** — nothing is pre-registered.

```python
from sie_x.transformers.loader import TransformerLoader
from sie_x.transformers.readability_transformer import ReadabilityTransformer

# Register once (e.g. at import time in your app factory)
TransformerLoader.register("readability", ReadabilityTransformer)

# With a concrete engine instance compatible with BaseTransformer.inject():
# loader = TransformerLoader(engine)
# readability = loader.load("readability")
# reranked = readability.transform_extraction(keywords)
```

Built-in domain keys in live code: **none** — register explicitly (see `ReadabilityTransformer` for a working example class). Archived implementations: `.archive/2026-04-15-removed/sie_x/transformers/`.

To register a new transformer:
1. Subclass `BaseTransformer` from `transformers/base.py`.
2. Call `TransformerLoader.register("domain_key", YourTransformerClass)` **before** `TransformerLoader(engine).load("domain_key")`.
3. There is **no** hard-coded list of domain transformers in `loader.py` after the 2026-04-15 rescue — archived implementations live under `.archive/2026-04-15-removed/sie_x/transformers/`.

---

## API surface

Primary server: `uvicorn sie_x.api.minimal_server:app`

| Endpoint | Auth | Description |
|---|---|---|
| `POST /token` | None | Login → Bearer token |
| `POST /extract` | Bearer | Single extraction + audit log |
| `POST /extract/batch` | Bearer | Up to 100 texts |
| `POST /extract/stream` | Bearer | SSE, chunk-by-chunk |
| `POST /extract/multilang` | Bearer | Auto-detect language (11 langs) |
| `GET /health` | None | Engine status, models loaded, uptime |
| `GET /metrics` | None | Prometheus scrape |
| `GET /models` | None | Loaded models + cache size |
| `GET /stats` | None | Totals: extractions, avg time, errors |
| `GET /languages` | None | Supported languages + detection stats |
| `GET /audit/search` | None* | Lookup by input hash (`hash=` query) |
| `GET /audit/lineage/{id}` | None* | Lineage trace |
| `GET /audit/compliance/report` | None* | GDPR/CCPA/HIPAA report |
| `GET /audit/status` | None* | Audit subsystem health |
| `POST /ab/experiment` | None* | Create A/B experiment |
| `GET /ab/assign/{experiment_name}/{user_id}` | None* | Deterministic assignment |
| `GET /ab/results/{experiment_name}` | None* | Stats + recommendation |
| `POST /ab/record/{experiment_name}` | None* | Track observation |
| `DELETE /ab/experiment/{experiment_name}` | None* | Remove experiment |
| `GET /registry/status` | None | ServiceRegistry snapshot (JSON) |
| `GET /knowledge/maps-routing-pack` (+ `/page`) | None | Optional offline pack; 404 if not configured |

\*Audit and A/B routes are **not** JWT-gated in code today — protect at the network boundary for production.

Extended routes (prefix `/api/v1`, in `api/routes.py`): **not** mounted by `minimal_server.py` unless you add `include_router` — verify before use.

Default credentials (mock DB): `admin/admin`, `user/user`. Replace `api/auth.py` mock with a real user store for production.

---

## Health checks

```python
from sie_x.health.validators import run_all
results = run_all()             # no engine, no ML deps required
results = run_all(engine=my_engine)
```

Three validators: `test_latency` (500ms limit), `test_accuracy` (2 gold cases, 80% threshold), `test_memory_usage` (RSS < 80% RAM, skips if `psutil` absent). Extracted from archived `agents/autonomous.py`.

---

## Adding a new capability

| You want to… | Build this | Location |
|---|---|---|
| Add domain-specific extraction logic | New `BaseTransformer` + `TransformerLoader.register("key", Cls)` | `transformers/your_transformer.py` |
| Add a new API endpoint | FastAPI router | `api/your_routes.py`, then `app.include_router(...)` in `minimal_server.py` |
| Add a reusable infrastructure module | Standalone module | Top-level package directory |
| Add a new extraction post-processor | Plugin (`PluginInterface` subclass) | Any directory; `PluginManager.discover_plugins(path)` |
| Extend the extraction engine itself | Subclass `SimpleSemanticEngine` or modify `core/engine.py` | Keep changes behind the existing method signatures |
| Add a pipeline step | Subclass `PipelineStep`, implement `execute()` | Anywhere; pass instance to `Pipeline.add_step()` |
| Add a domain output adapter | Subclass `BaseAdapter`, implement 3 methods, write prompt template | `adapters/your_adapter.py`, register via `AdapterRegistry.register()` |
| Check interface compliance | `check_compliance(MyClass, SomeProtocol)` | `core/contracts.py` |

---

## Anti-patterns

- Do not import from `agents/autonomous.py` — requires Ray cluster; module is archived
- Do not import from `federated/learning.py` — PySyft 0.2 API removed; will `ImportError`
- Do not import `training/active_learning.py` without fixing the missing `logger` definition first (NameError on first feedback cycle)
- Do not use `multilingual/engine.py` for the primary 11-language API path — use `core/language_detector.py` (`MultiLangEngine`) instead; these are separate classes
- Do not mount `monitoring/observability.py` and `monitoring/metrics.py` in the same process without the deduplication fix — duplicate Prometheus counter names cause a `ValueError` at import
- Do not rely on `api/middleware.py` for request auth — it exists but is not mounted in `minimal_server.py`; the server uses `api/auth.py` dependency injection instead
- Do not use `allow_origins=["*"]` in production without reviewing the CORS TODO in `minimal_server.py`
- Do not call `from sie_x.explainability import ExplainableExtractor` — `__init__.py` is missing; use `from sie_x.explainability.xai import ExplainableExtractor`
- Do not treat `orchestration/langchain_integration.py` as current — imports use legacy LangChain 0.0.x paths; shimming needed for LangChain 0.1+

---

## Known limitations

| Issue | Original | Status post-rescue |
|---|---|---|
| `GraphOptimizer` in `graph/__init__.py` is a no-op stub | OPEN | Remains; ADVANCED/ULTRA modes silently skip graph optimization |
| `multilingual/engine.py` claimed 100+ languages; had 4 | OPEN | Extended to 21 configs in Challenge A; full 100+ not yet built |
| `training/active_learning.py` — `logger` undefined | OPEN | Not rescued; NameError on first feedback cycle |
| `auth/enterprise.py` not wired to `minimal_server.py` | OPEN | Remains; server uses simpler mock auth |
| `api/middleware.py` not mounted | OPEN | Remains; exists but orphaned |
| `explainability/xai.py` missing `__init__.py` | OPEN | Not rescued; import must be explicit |
| `explainability/xai.py` line 496 bug (single-word re-extract) | OPEN | Not rescued; IndexError on some keywords |
| `monitoring/observability.py` OTLP endpoint hardcoded | PARTIALLY FIXED | Set `OTEL_EXPORTER_OTLP_ENDPOINT` to override |
| `orchestration/langchain_integration.py` stale imports | OPEN | Needs LangChain 0.1+ shim |
| `agents/autonomous.py` Ray dependency, multiple broken method calls | RESOLVED by archive | Validators extracted to `health/validators.py` |
| `federated/learning.py` PySyft 0.2 incompatibility | RESOLVED by archive | Preserved with TODO for Flower/OpenFL rewrite |
| `audit/lineage.py` SQLAlchemy 1.x `.query()` in async context | FIXED | Replaced with `select()` + `scalars()` in Challenge B |
| `testing/ab_framework.py` missing `logger` definition | FIXED | Added in Challenge C |
| `monitoring/metrics.py` + `observability.py` duplicate counters | FIXED | Deduplicated in Challenge D |

---

## Dependencies

| Package | Required? | Used by |
|---|---|---|
| `fastapi`, `uvicorn` | Required | API server |
| `pydantic` | Required | All models |
| `python-jose`, `passlib`, `bcrypt` | Required | JWT auth |
| `httpx` | Required | SDK client, URL analysis |
| `sqlalchemy[asyncio]`, `aiosqlite` | Required (audit trail) | `audit/lineage.py` |
| `scipy`, `numpy` | Required (A/B) | `testing/ab_framework.py` |
| `spacy` | Required (extraction) | `core/engine.py`, extractors |
| `sentence-transformers` | ML — optional | Full extraction quality; falls back to frequency scoring |
| `torch` | ML — optional | GPU mode, `SemanticIntelligenceEngine` |
| `faiss-cpu` or `faiss-gpu` | ML — optional | BALANCED/ADVANCED/ULTRA modes |
| `transformers` | ML — optional | Tokenizer for chunking, multilingual models |
| `shap`, `lime` | ML — optional | `explainability/xai.py`, `cross_lingual/attribution.py` |
| `sklearn` | ML — optional | Clustering, A/B analysis, SEO transformer |
| `networkx` | ML — optional | Graph scoring, audit lineage |
| `prometheus_client` | Optional | Metrics; graceful no-op if absent |
| `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-grpc` | Optional | Distributed tracing |
| `structlog` | Optional | Structured logging; falls back to stdlib |
| `redis`, `aioredis` | Optional | Distributed cache |
| `aiomcache` | Optional | Memcached fallback |
| `optuna` | Optional | `automl/optimizer.py` |
| `psutil` | Optional | `health/validators.py` memory check |
| `plotly` | Optional | `explainability/xai.py` visualizations |

---

## File inventory

| Directory | Purpose |
|---|---|
| `core/` | Extraction engines, models, resilience, streaming, `language_detector` (`MultiLangEngine`), pipeline, config, contracts, registry |
| `transformers/` | `loader.py`, `base.py`, `readability_transformer.py`; archived domain TFs under `.archive/` |
| `api/` | `minimal_server.py` (main app), `auth.py`, `audit_routes.py`, `ab_routes.py`; `routes.py` / `middleware.py` exist but are not mounted by default |
| `auth/` | Enterprise SSO (OIDC/SAML/LDAP) — unwired, use for future enterprise auth |
| `adapters/` | Domain adapters: BaseAdapter, AdapterRegistry, ContentWriterAdapter |
| `integrations/` | Package placeholder — BACOWR adapter archived under `.archive/.../integrations/` |
| `sdk/python/` | HTTP client (sync+async) and enterprise SDK |
| `cross_lingual/` | Cross-lingual attribution (NEW — Challenge A) |
| `audit/` | SQLAlchemy async audit trail + compliance reports |
| `testing/` | A/B testing framework with Thompson sampling |
| `monitoring/` | Prometheus metrics (wired) + OpenTelemetry observability |
| `health/` | Standalone validators extracted from archived agents |
| `explainability/` | LIME + graph + counterfactual XAI (import via `.xai` explicitly) |
| `chunking/` | DocumentChunker + SlidingWindowChunker (wired to core engine) |
| `cache/` | In-memory LRU (engine) + FallbackCache Redis/Memcached (auth) |
| `orchestration/` | LangChain/LlamaIndex adapters (stale imports — check before using) |
| `streaming/` | Kafka pipeline + WebSocket streaming (requires infra) |
| `multilingual/` | 21-language configs, LaBSE/XLM-RoBERTa (use cross_lingual for attribution) |
| `plugins/` | Plugin lifecycle manager — wiring to engine not yet done |
| `automl/` | Optuna hyperparameter optimizer — no production entrypoint |
| `export/` | JSON/CSV/GraphML/embedding export |
| `graph/` | Stub only — graph logic lives in `core/engine.py` |
| `agents/` | ARCHIVED — Ray Serve agents; use `health/validators.py` instead |
| `federated/` | ARCHIVED — PySyft 0.2; preserved for Flower/OpenFL rewrite |
| `training/` | Active learning pipeline — has logger bug, not rescued |
| `.archive/` | Pre-rescue snapshots — do not import |
| `examples/` | Empty in live tree; archived demos under `.archive/.../examples/` |
| `prompts/` | BACOWR AI writer system prompt |

Per-file layout + Graphify-style inventory appendix: [`FULL_SYSTEM_ARCHITECTURE.md`](FULL_SYSTEM_ARCHITECTURE.md). Historical v2.1 snapshot: `inaktuella/FULL_SYSTEM_ARCHITECTURE_v2.1.txt`.
