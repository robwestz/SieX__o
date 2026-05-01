# Moved

This file's canonical location is now [`docs/exec-plans/active/task_plan.md`](docs/exec-plans/active/task_plan.md).

<!-- original content preserved below for git history only -->
# SiE_Xo + GraphifyLabs — Master Task Plan

**Created:** 2026-04-26 (Robin asleep, Claude executing)
**Mode:** SAFE — no irreversible actions until Robin confirms in the morning

## Phase 0 — Setup (DONE tonight)
- [x] Memory captured: merger plan, PCB Synapse follow-up, dual-audience design rationale
- [x] Devin handoff prompt written (`DEVIN_HANDOFF.md`)
- [x] Task plan + progress tracker

## Phase 1 — Repo Merge (Devin, overnight, ~3–6h)
Owner: **Devin** (autonomous, $13k API budget)
Deliverable: feature branch `feat/merge-siexo-graphify` + `MERGE_REPORT.md` + `wiki/`
Constraint: SAFE mode, no public push, no merge to main

## Phase 2 — Integration Glue (Claude Opus, morning Robin-supervised)
Owner: **Claude Opus** + Robin awake
Deliverable: working end-to-end path `file → AST → graph → FAISS → query`
Depends on: Phase 1 + Robin's review of `MERGE_REPORT.md`
Key decision: **system of record** — graph DB or FAISS? (Default recommendation: graph DB as truth, FAISS rebuilt from graph events.)

## Phase 3 — Domain Adapters (Codex/Windsurf via Devin API, parallel)
Owner: dispatched by Devin to sub-agents
Deliverable: medical / legal / financial / SEO transformer adapters
Depends on: Phase 2 interface signed off

## Phase 4 — UX Layer for "Simpler Minds" (later sprint)
Per memory: dual-audience design — power users + non-technical users.
Out of scope tonight.

## Phase 5 — PCB Synapse (separate next project)
Out of scope. PCB Synapse reuses ~80% of merged components → "the only SEO tool needed".

---

## Open architectural questions for Robin
1. System of record: graph DB (Neo4j? Postgres + pgvector?) or FAISS?
2. Does `github.com/robwestz/SieX__o` already exist? If not, Robin creates it (manual or `gh repo create`).
3. License for the public repo.
4. CI runner: GitHub Actions or self-hosted?
