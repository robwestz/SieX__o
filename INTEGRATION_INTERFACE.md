# Moved

This file's canonical location is now [`docs/references/INTEGRATION_INTERFACE.md`](docs/references/INTEGRATION_INTERFACE.md).

<!-- original content preserved below for git history only -->
# INTEGRATION_INTERFACE.md

**Author:** Claude Opus 4.7 (1M, background research agent)
**For:** Robin Westerlund — read alongside Devin's `MERGE_REPORT.md` and Kimi K2.6's `KIMI_REVIEW.md`
**Generated:** 2026-04-26 (overnight)
**Method:** Read-only inspection of the two source repos + the architecture docs. Where the docs and code disagree, both views are recorded; I have not picked sides.

---

## 0. Reality check before you read anything else

This is the single most important finding of the night. The architecture docs (`COMBINED_ARCHITECTURE.md`, `README_INTEGRATION.md`) and the source code disagree sharply. You need to know this before you make any decisions.

| Claim in docs | Evidence in source |
|---|---|
| "SiE_Xo is ~85% complete: GPU/FAISS, OIDC/SAML/LDAP, Kafka streaming, Ray Serve, 14 REST endpoints, A/B testing, 100+ language support, 5 domain transformers" | **The directory `C:\Virtuell hd\SiE_Xo\SiE_Xo\` is empty** (only contains a `.codeboarding/` subfolder with a `.codeboardingignore` file). There is no SiE_Xo source code in this workspace at all. [verified] |
| `sie_x_graphify/` is the merged target with `core/`, `graph/`, `transformers/`, `api/`, `enterprise/`, `ingestion/`, `query/`, `deployment/` subdirs | Only 5 files exist: `__init__.py`, `core/knowledge_graph.py`, `core/semantic_engine.py`, `api/unified_client.py`, `api/fastapi_server.py`. The other subdirs do not exist on disk. [verified] |
| FAISS is the vector index | **No FAISS code anywhere.** `faiss-cpu` is listed in `setup.py` install_requires but never imported. The actual vector store in `sie_x_graphify/core/knowledge_graph.py` is an in-memory dict + manual cosine similarity loop over every node. [verified] |
| Kafka streaming pipeline | **No Kafka code.** `kafka-python` is in `setup.py` but never imported in any `.py` file. The "real-time" path is a `watchdog` filesystem observer in `fastapi_server.py::watch_directory_task`. [verified] |
| OIDC/SAML/LDAP enterprise auth | **No auth code.** `python-jose` is in `setup.py`. The only "enterprise" code is a stub endpoint that returns `{"enterprise_mode": False, "message": "Enterprise features coming soon"}`. [verified] |
| Domain transformers (medical / legal / financial / SEO) | **None exist.** No `transformers/` directory in `sie_x_graphify/`. [verified] |
| Ray Serve agents, A/B testing | No matches in source. [verified] |
| AST extraction for ~20 languages, Leiden clustering, incremental updates | **All real and working in `graphify-5/graphify/`.** This is the only substantial codebase in the merge. [verified] |

**Practical implication:** "merging two engines" is misleading framing. There is **one real engine** (graphify-5, ~20 modules of working code) and **one aspirational scaffold** (`sie_x_graphify/`, ~700 lines, 5 files, demo quality). The scaffold uses different technology than the docs claim (NetworkX + an O(N²) similarity loop, not FAISS; watchdog, not Kafka; stub endpoints, not OIDC).

What Devin will actually be merging is graphify-5's code into a directory shaped by `sie_x_graphify`'s skeleton. Anything labelled "SiE_Xo" beyond ~700 lines of scaffold is currently vapor in this workspace.

---

## 1. Executive summary — 5 bullets

1. **There is no semantic engine to integrate with yet.** The "SiE_Xo 85% complete" claim is not supported by code in this workspace. Treat the night's work as building a graph engine + thin semantic shim, not merging two mature systems.
2. **Make the graph the system of record.** graphify-5 already has a durable, validated, schema-checked, hash-cached, on-disk artifact (`graphify-out/graph.json`). The "FAISS index" the docs reference does not exist. Defining the graph as truth and treating embeddings as a derived projection rebuilt from the graph is the only path consistent with what's actually on disk.
3. **Adopt graphify-5's node/edge schema as the canonical contract.** It is already validated by `graphify/validate.py`, has confidence labels (`EXTRACTED|INFERRED|AMBIGUOUS`), source-location tracking, and incremental cache keys. The `sie_x_graphify` scaffold's `GraphNode`/`GraphEdge` dataclasses are weaker (no confidence, no schema validator) and should be replaced or extended, not the reverse.
4. **The "incremental patches vs Kafka streaming" question is moot.** Neither Kafka nor SiE_Xo's streaming pipeline exists in source. graphify-5 already has a working incremental path: `watch.py` → debounce → re-extract changed files → `build_merge()` → atomic `graph.json` rewrite. That path is good enough for Phase 2; Kafka can be deferred to whenever a real streaming source materializes.
5. **Phase 2 first commit (recommendation):** wire graphify-5's `extract → build → cluster` pipeline into `sie_x_graphify/api/fastapi_server.py` as the actual implementation of `KnowledgeGraphEngine`. Add a `POST /api/v1/ingest/file` and `POST /api/v1/query` that round-trip a single file end-to-end. This is the smallest slice that proves the merge works and lets every later question be answered against working code instead of marketing copy.

---

## 2. Concrete data model — what the two engines actually expose

### 2.1 graphify-5 canonical schema (verified, enforced by `graphify/validate.py`)

This is the schema every extractor in graphify produces and that `build_from_json` consumes.

```python
# Node — required fields enforced in graphify/validate.py
{
    "id": str,                 # stable, normalized via _make_id (lowercase, alnum + underscore)
    "label": str,              # human-readable name
    "file_type": Literal["code", "document", "paper", "image", "rationale"],
    "source_file": str,        # path; relative when produced by watch._relativize_source_files
    # Optional but commonly present:
    "source_location": str,    # e.g. "L42"
    "norm_label": str,         # diacritic-stripped lowercase, used by serve.py search
    "community": int,          # set after cluster(); 0 = largest community
    "embedding": list[float],  # NOT in current graphify; would be added by semantic pass
}

# Edge — required fields enforced in graphify/validate.py
{
    "source": str,             # node id
    "target": str,             # node id
    "relation": str,           # e.g. "calls", "imports", "imports_from", "uses", "contains", "semantic_similarity"
    "confidence": Literal["EXTRACTED", "INFERRED", "AMBIGUOUS"],
    "source_file": str,
    # Optional:
    "source_location": str,    # e.g. "L42"
    "weight": float,
}

# Whole-graph artifact (graphify-out/graph.json)
{
    "nodes": list[Node],
    "edges": list[Edge],   # NetworkX <=3.1 used "links"; build.py handles both
    "hyperedges": list[dict],
    "input_tokens": int,
    "output_tokens": int,
}
```

### 2.2 sie_x_graphify scaffold types (verified, in `core/knowledge_graph.py` and `core/semantic_engine.py`)

```python
@dataclass
class GraphNode:
    id: str
    type: str                  # "code" | "document" | "meeting" | "concept" | "entity"
    content: str               # full text — graphify never stores this on the node
    metadata: Dict[str, Any]
    embeddings: Optional[List[float]] = None
    cluster_id: Optional[int] = None

@dataclass
class GraphEdge:
    source: str
    target: str
    relationship: str          # NB: graphify uses "relation"
    weight: float
    metadata: Dict[str, Any]

@dataclass
class Keyword:                 # from semantic_engine
    text: str
    score: float
    type: str                  # "entity" | "concept" | "topic"
    count: int
    confidence: float
    positions: List[Dict[str, int]]
    related_terms: List[str] = None
    semantic_cluster: Optional[int] = None
    metadata: Dict[str, Any] = None

class ExtractionOptions(BaseModel):
    top_k: int = 20
    min_confidence: float = 0.1
    include_entities: bool = True
    include_concepts: bool = True
    language: str = "en"
    enable_clustering: bool = True
```

### 2.3 Recommended unified types

These are what I recommend Phase 2 settles on. Names align with graphify-5's existing schema (the only one with a validator on disk), with the additions needed to carry semantic data.

```python
# In sie_x_graphify/core/types.py (new module)
from typing import Literal, TypedDict, NotRequired

Confidence = Literal["EXTRACTED", "INFERRED", "AMBIGUOUS"]
FileType   = Literal["code", "document", "paper", "image", "rationale"]
Relation   = Literal[
    "calls", "imports", "imports_from", "uses", "contains",
    "extends", "implements",
    "semantic_similarity",        # added by semantic pass
    "mentions",                   # entity-in-document
    "co_occurs",                  # statistical
]

class Node(TypedDict):
    id: str
    label: str
    file_type: FileType
    source_file: str
    source_location: NotRequired[str]
    norm_label: NotRequired[str]
    community: NotRequired[int]
    # New fields the semantic pass adds; absence = "not embedded yet":
    embedding: NotRequired[list[float]]
    embedding_model: NotRequired[str]    # e.g. "all-mpnet-base-v2"
    embedding_dim: NotRequired[int]
    semantic_keywords: NotRequired[list[str]]
    content_hash: NotRequired[str]       # sha256 of body, for incremental triggers

class Edge(TypedDict):
    source: str
    target: str
    relation: Relation
    confidence: Confidence
    source_file: str
    source_location: NotRequired[str]
    weight: NotRequired[float]
    similarity: NotRequired[float]       # set when relation == "semantic_similarity"

class Extraction(TypedDict):
    nodes: list[Node]
    edges: list[Edge]
    hyperedges: NotRequired[list[dict]]
    input_tokens: NotRequired[int]
    output_tokens: NotRequired[int]
```

The point of using graphify's vocabulary (`relation`, `confidence`, `source_file`, `EXTRACTED|INFERRED|AMBIGUOUS`) is that `validate_extraction()` and `build_from_json()` already enforce it. The sie_x_graphify scaffold's `relationship` and freeform `weight` would have to be translated at every boundary; cheaper to delete them.

### 2.4 Query API surface (proposed, grounded in what exists)

```python
# In sie_x_graphify/api/types.py (new)
class QueryMode(str, Enum):
    SEMANTIC = "semantic"   # nearest-neighbor over embeddings
    GRAPH    = "graph"      # graphify serve.py BFS/DFS traversal
    HYBRID   = "hybrid"     # semantic to seed nodes, then graph traversal

class UnifiedQueryRequest(BaseModel):
    query: str
    mode: QueryMode = QueryMode.HYBRID
    max_results: int = 10
    max_depth: int = 3                            # graph traversal depth
    min_similarity: float = 0.5
    file_types: Optional[list[FileType]] = None
    confidence_floor: Optional[Confidence] = None # filter edges below this
    token_budget: int = 2000                      # match graphify serve.py default

class QueryHit(BaseModel):
    node_id: str
    label: str
    file_type: FileType
    source_file: str
    source_location: Optional[str] = None
    semantic_score: Optional[float] = None        # 0..1 cosine
    graph_distance: Optional[int] = None          # hops from seed
    community: Optional[int] = None
    snippet: Optional[str] = None                 # for UI; not stored in graph.json

class UnifiedQueryResponse(BaseModel):
    query: str
    mode: QueryMode
    seed_nodes: list[str]                         # which nodes the query landed on
    hits: list[QueryHit]
    subgraph: Optional[dict] = None               # {nodes, edges} subset for visualization
    stats: dict                                   # latency, total_nodes, total_edges
```

Endpoint surface (replaces the 14 imaginary SiE_Xo endpoints):

```
POST /api/v1/ingest/file        # one file → AST + semantic pass → graph patch
POST /api/v1/ingest/directory   # bulk; uses graphify's detect()
POST /api/v1/ingest/url         # delegates to graphify.ingest.ingest()
GET  /api/v1/graph/node/{id}
GET  /api/v1/graph/neighbors/{id}?relation=calls
GET  /api/v1/graph/community/{id}
GET  /api/v1/graph/god_nodes?top=10
GET  /api/v1/graph/shortest_path?source=A&target=B
POST /api/v1/query              # the unified one above
GET  /api/v1/health
GET  /api/v1/stats
```

These map 1:1 to graphify's MCP tools in `serve.py` (`query_graph`, `get_node`, `get_neighbors`, `get_community`, `god_nodes`, `graph_stats`, `shortest_path`) plus the unified semantic+graph endpoint that doesn't exist yet. Nothing here requires Kafka, FAISS, or OIDC to ship.

---

## 3. Write path — ingest a document end-to-end

The numbered path below is what Phase 2 should actually build. Every step references real code that exists today; the only new code is the glue.

```
1. Client → POST /api/v1/ingest/file {path, content?}
2. fastapi_server validates path via graphify.security style guard
3. graphify.detect.classify_file(path) → FileType
4. graphify.cache.load_cached(path)        # SHA256 of body; portable across machines
   ├── hit  → reuse cached extraction; goto 7
   └── miss → continue
5. graphify.extract.extract([path]) → Extraction dict
   • Code files: tree-sitter AST walk via LanguageConfig (Python, JS/TS, Java, Go, Rust, C/C++, ...)
   • Doc/paper/image files: returns nothing today (in graphify-5 these need the
     LLM-backed semantic pass that watch.py flags via `needs_update` file).
6. graphify.cache.save_cached(path, extraction)
7. SEMANTIC PASS (new code): for each new node n with no `embedding`:
       n["embedding"] = SentenceTransformer.encode(n["label"] + " " + n.get("snippet", ""))
       n["embedding_model"] = "all-mpnet-base-v2"
       n["content_hash"] = sha256(...)
   For each pair of new nodes with cosine ≥ 0.7, add a "semantic_similarity"
   edge with confidence="INFERRED". (Cap pair count to avoid O(N²) blowup —
   limit to within-community pairs once cluster() has been run, or top-k via
   approximate-NN. FAISS would slot in here if/when added.)
8. graphify.build.build_merge(new_chunks, "graphify-out/graph.json")
   • Reads existing graph.json
   • Merges new nodes/edges (idempotent — same id overwrites)
   • Auto dedups by normalized label
   • Refuses to shrink graph silently (raises ValueError unless prune_sources passed)
9. graphify.cluster.cluster(G) → Leiden communities (graspologic) or Louvain fallback
   Update node["community"] in-place.
10. graphify.export.to_json(G, communities, "graphify-out/graph.json")  # atomic rewrite
11. (Optional) graphify.export.to_html(G, ...) for interactive viz, skipped if N>5000
12. Emit ChangeEvent on internal pub/sub:
       {"type": "graph.updated", "added_nodes": [...], "added_edges": [...]}
    Anyone listening (a future FAISS index, a websocket, a Kafka producer)
    rebuilds itself by replaying these events.
13. Response → {"node_ids": [...], "graph_version": <hash>, "stats": {...}}
```

**Notes on transactional boundary:** step 8 (`build_merge`) writes a new `graph.json` atomically; until that write succeeds, the graph hasn't changed. The semantic embedding (step 7) is computed *before* the write and stored *on* the nodes, so the embedding ships in the same atomic write. This makes the graph the single point of failure and the single point of truth — exactly what makes the "graph as system of record" decision concrete.

**Observed contradiction:** the scaffold's `KnowledgeGraphEngine.add_content()` does an O(N²) similarity scan across **all existing nodes** on every insert (lines 127–153 of `core/knowledge_graph.py`) and persists nothing except the hash table. That will collapse around 5–10k nodes. graphify's flow above does not have this property. Use graphify's flow.

---

## 4. Query path — same level of detail

```
1. Client → POST /api/v1/query {query, mode="hybrid", max_results=10, max_depth=3}
2. Server lazy-loads graph.json (via networkx.readwrite.json_graph.node_link_graph,
   compatible with both edges= and links= per build.py line 49–50)
3. Branch on mode:

   mode == "semantic":
     a. q_emb = SentenceTransformer.encode(query)
     b. Score every node with embedding by cosine; top max_results
     c. Return hits, no subgraph

   mode == "graph":
     a. terms = [t.lower() for t in query.split() if len(t) > 2]
     b. graphify.serve._score_nodes(G, terms) → seed nodes by label/source match
     c. graphify.serve._bfs(G, seeds[:3], depth=max_depth)
     d. graphify.serve._subgraph_to_text(G, nodes, edges, token_budget)
     e. Return hits + subgraph

   mode == "hybrid" (recommended default):
     a. q_emb = SentenceTransformer.encode(query)
     b. semantic_seeds = top-5 nodes by cosine similarity (≥ min_similarity)
     c. lexical_seeds = graphify.serve._score_nodes(G, terms)[:5]
     d. seeds = union(semantic_seeds, lexical_seeds)
     e. nodes, edges = _bfs(G, seeds, max_depth)
     f. Re-rank nodes by:  semantic_score * 0.6 + (1/(1+graph_distance)) * 0.4
     g. Truncate to max_results, build QueryHit list, attach subgraph

4. Optional: if request includes `save_query=True`, call
   graphify.ingest.save_query_result(question, answer, memory_dir)
   so the Q/A becomes a node on the next ingest cycle (closes the feedback loop;
   exists in graphify-5/graphify/ingest.py lines 238–286).
5. Response → UnifiedQueryResponse
```

### Latency / cost notes (grounded)

- `serve.py` already token-budgets its output (`_subgraph_to_text` line 92, default 2000 tokens / ~6KB chars). Keep that budget.
- The naive cosine loop in `core/knowledge_graph.py::_calculate_similarity` is fine up to ~5k nodes; past that, swap in numpy bulk matmul (one matrix multiply for all nodes at once), then FAISS only when you need cross-process or persistent vector index. Don't pretend you have FAISS today.

---

## 5. Failure modes — 5 specific scenarios + recommended behavior

### 5.1 Graph write succeeds but vector embedding write fails
**Today:** can't happen — embeddings are stored on the node, in `graph.json`, in one write.
**Recommended invariant:** keep it that way. If you later add an external vector store (FAISS/Qdrant/pgvector), make it a **derived index** rebuilt from `graph.json` on startup and updated by replaying graph events. Never let it be the source of truth. Recovery: rebuild from graph.json.

### 5.2 AST extraction fails on a file (tree-sitter parse error, unsupported language, encoding)
**Today (graphify-5):** `extract.py` skips, `validate.py` warns, `build.py` continues. Confidence labels propagate (`EXTRACTED` only when AST gives it; LLM passes mark `INFERRED`).
**Recommended:** preserve graphify's "warn and continue" semantics. The ingest API should return `partial_success` with a list of `{path, error, recoverable}`. Do not 500 the whole batch on one bad file.

### 5.3 Graph file corruption (`graph.json` half-written, JSON parse error)
**Today:** `graphify/serve.py:_load_graph` exits with a stderr message. `build_merge` reads the file with no atomic write guard.
**Recommended:** make all writes go to `graph.json.tmp` then `os.replace()`. Keep the previous `graph.json` as `graph.json.bak` for one generation. On `JSONDecodeError`, fall back to `.bak` and re-emit warnings to logs. Never auto-rebuild from scratch — a bad write is recoverable; a silent rebuild loses semantic-pass data that took LLM tokens to produce.

### 5.4 Concurrent ingest while a query is in flight
**Today:** undefined behavior. `KnowledgeGraphEngine.graph` is an in-memory NetworkX `DiGraph` mutated without locks. Two `add_content` calls race; queries see partial state.
**Recommended:** single-writer model. All mutations go through one `asyncio.Queue` consumer that owns the graph. Readers get a snapshot reference (NetworkX graphs are mutable, so each writer-side commit replaces the global reference: `app.state.graph = new_G`). Readers never block writers, writers never corrupt readers. Also the cleanest path to multi-process later (writer becomes its own service).

### 5.5 Embedding model changes (e.g. swap `all-mpnet-base-v2` → a domain-tuned model)
**Today:** would silently mix incompatible vectors; cosine similarity scores become meaningless.
**Recommended:** every embedding carries `embedding_model` and `embedding_dim` fields (see §2.3). On startup, compare the configured model against what's in the first node with `embedding`. If they disagree, refuse to start in `--strict` mode, or trigger a re-embed-all background job in `--migrate` mode. Never silently mix.

### Bonus — failure mode 6, which the docs hide
The `sie_x_graphify` scaffold's `_create_semantic_relationships` adds an edge for every pair with cosine > 0.7. On a graph with 10k nodes, this is up to 50M pair comparisons per insert and potentially millions of edges. It will OOM. Either (a) gate it behind community membership (only score within-community pairs after `cluster()`), or (b) use approximate-NN. Pick before you ship.

---

## 6. Open questions Robin must answer (max 5, one sentence each)

1. **System of record:** confirm graph (NetworkX + `graph.json`) — not FAISS, not Neo4j — is truth for Phase 2, and that any vector store added later is a derived index?
2. **Where does the ~85%-complete SiE_Xo code actually live?** It is not in this workspace; is it on another branch, another machine, or does it not exist yet?
3. **Embedding model:** standardize on `all-mpnet-base-v2` (what the scaffold uses) or pick something else now, before any embeddings get persisted?
4. **Confidence semantics for the semantic pass:** do similarity-based edges count as `INFERRED` (my default) or do you want a fourth label like `STATISTICAL` to keep them visually separable in `GRAPH_REPORT.md`?
5. **Storage durability:** stay with file-on-disk `graph.json` (works today, on-device, air-gap-friendly) or jump straight to Postgres + pgvector (better for multi-writer / team-graphs feature, but new dependency)?

---

## 7. Phase 2 first commit — smallest end-to-end working slice

**Goal:** one file in → one query out. Single PR. ≤ 200 lines of new code. Provable by running it.

### What it does

```bash
$ python -m sie_x_graphify.api.fastapi_server &
$ curl -X POST http://localhost:8000/api/v1/ingest/file \
       -d '{"path": "graphify-5/graphify/build.py"}'
{"node_ids": ["graphify_5_graphify_build_py", "build_from_json", ...], "graph_version": "..."}

$ curl -X POST http://localhost:8000/api/v1/query \
       -d '{"query": "how does deduplication work", "mode": "hybrid", "max_results": 5}'
{"hits": [{"node_id": "deduplicate_by_label", "label": "deduplicate_by_label",
           "source_file": "graphify-5/graphify/build.py",
           "source_location": "L135", "semantic_score": 0.81, "graph_distance": 0,
           "community": 2}, ...], ...}
```

### Concretely, what to write

1. **`sie_x_graphify/core/types.py`** (new, ~40 lines): the TypedDicts in §2.3. No logic. Just the contract.
2. **Replace `sie_x_graphify/core/knowledge_graph.py`** (~100 lines net change): delete the in-memory `nx.DiGraph` + O(N²) similarity. Make `KnowledgeGraphEngine` a thin wrapper that:
   - holds a path to `graphify-out/graph.json`
   - delegates `add_content` to `graphify.extract.extract` + a new `_semantic_enrich(extraction)` helper + `graphify.build.build_merge`
   - delegates `query_graph` to `graphify.serve._score_nodes` + `_bfs` (functions are already extractable; if not, copy-paste them — they're 30 lines total).
3. **`sie_x_graphify/core/semantic_engine.py`** survives but only `extract_async` and `_get_embeddings` are kept. Drop the DBSCAN clustering (graphify's Leiden is better); drop the cache (graphify already has a SHA256 cache). Net ~80 lines.
4. **`sie_x_graphify/api/fastapi_server.py`** — keep the FastAPI scaffolding, replace the bodies of `/ingest/*` and `/query` with calls into the new engine.
5. **One test:** `tests/test_e2e.py` — write a 30-line `build.py` to a tmp path, ingest it, query it, assert the result contains a node from that file with a `semantic_score`. That test is the contract.

### What this commit deliberately does NOT do

- No FAISS. No Kafka. No OIDC. No domain transformers. No GraphQL. No WebSocket. No team graphs. No A/B testing. No Ray Serve. No multi-tenant.
- No Neo4j. No Postgres. The artifact stays a single `graph.json` on disk.
- No 14 endpoints. Six endpoints (`/health`, `/stats`, `/ingest/file`, `/query`, `/graph/node/{id}`, `/graph/neighbors/{id}`).

### Why this is the right slice

Every promise the docs make can be added later as an opt-in module **once the round-trip works**. None of those promises can be added meaningfully *before* the round-trip works, because they all assume a graph that gets data in and answers questions out. Build that first, in working code, in one PR Robin can read in 20 minutes; everything else is then a sequence of additive PRs against a green test.

It also forces "system of record" to resolve itself by construction: if `graph.json` is what you write to and read from, it is the system of record, full stop. The decision becomes the code.

---

## 8. Appendix — files I actually read (for traceability)

Architecture / planning docs:
- `C:\Virtuell hd\SiE_Xo\COMBINED_ARCHITECTURE.md`
- `C:\Virtuell hd\SiE_Xo\README_INTEGRATION.md`
- `C:\Virtuell hd\SiE_Xo\progress.md`
- `C:\Virtuell hd\SiE_Xo\task_plan.md`
- `C:\Virtuell hd\SiE_Xo\setup.py`
- `C:\Virtuell hd\SiE_Xo\graphify-5\ARCHITECTURE.md`

`sie_x_graphify` scaffold (entire codebase):
- `C:\Virtuell hd\SiE_Xo\sie_x_graphify\__init__.py`
- `C:\Virtuell hd\SiE_Xo\sie_x_graphify\core\knowledge_graph.py`
- `C:\Virtuell hd\SiE_Xo\sie_x_graphify\core\semantic_engine.py`
- `C:\Virtuell hd\SiE_Xo\sie_x_graphify\api\unified_client.py`
- `C:\Virtuell hd\SiE_Xo\sie_x_graphify\api\fastapi_server.py`

graphify-5 (selected real code):
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\__init__.py`
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\extract.py` (first 200 lines; it is large)
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\build.py`
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\watch.py`
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\serve.py`
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\cluster.py` (first 120 lines)
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\analyze.py` (first 120 lines)
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\export.py` (first 80 lines)
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\detect.py` (first 100 lines)
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\cache.py` (first 80 lines)
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\validate.py`
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\manifest.py`
- `C:\Virtuell hd\SiE_Xo\graphify-5\graphify\ingest.py` (could not read full file — exceeds 25k tokens; read enough to confirm it is real and substantial)

What I did **not** read because it does not exist on disk:
- `SiE_Xo/SiE_Xo/core/`, `api/`, `transformers/`, `enterprise/`, `streaming/` — the directory `SiE_Xo/SiE_Xo/` contains only `.codeboarding/`. Anything claimed about FAISS, Kafka, OIDC, Ray Serve, A/B testing, the 14 endpoints, the 5 transformers is `[unverified]` against this workspace.

---

*End of file. Single deliverable. No other side effects performed.*
