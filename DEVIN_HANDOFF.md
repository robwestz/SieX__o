# Moved

This file's canonical location is now [`docs/exec-plans/completed/DEVIN_HANDOFF.md`](docs/exec-plans/completed/DEVIN_HANDOFF.md).

<!-- original content preserved below for git history only -->
# Devin Handoff — SiE_Xo + GraphifyLabs Merger

**Mode: SAFE.** Branches only. No merge to `main`. No public push unless `github.com/robwestz/SieX__o` is confirmed by Robin.

## ⚠ READ BEFORE PASTING

Overnight analysis found the source repos do NOT match the architecture docs. `SiE_Xo/` is essentially empty in this workspace; `graphify-5/` is the real codebase. The task may need to switch from "merge two repos" to "build SiE_Xo features on top of graphify-5". The prompt below now includes a pre-flight check that tells Devin to verify and switch modes if needed. **Read `INTEGRATION_INTERFACE.md` first** — it has the full picture.

If your real SiE_Xo lives on another machine/branch, pull it into this workspace before pasting, and the original merge plan applies.

---

## Paste this into Devin

> **PRE-FLIGHT CHECK (do this first, before any other action):**
> 1. Read `C:\Virtuell hd\SiE_Xo\INTEGRATION_INTERFACE.md` — the overnight ground-truth analysis.
> 2. List the contents of `C:\Virtuell hd\SiE_Xo\SiE_Xo\`. If the only meaningful subdir is `.codeboarding/` and there is no `sie_x/` or `src/` with substantive Python code, **switch to BUILD MODE** (defined below) and skip the merge plan. Otherwise proceed with the original merge plan.
>
> ---
>
> **MODE A — MERGE (only if SiE_Xo source actually exists):**
>
> **Task:** Merge two local repos into a unified codebase per the architecture you already wrote in `COMBINED_ARCHITECTURE.md` and `README_INTEGRATION.md`.
>
> **Source repos (local on disk):**
> - `C:\Virtuell hd\SiE_Xo\SiE_Xo` — semantic engine, ~85% complete
> - `C:\Virtuell hd\SiE_Xo\graphify-5` — knowledge graph engine
>
> **Target structure:** `SiE_Xo_Graphify/` per the directory tree in `COMBINED_ARCHITECTURE.md` (core/, graph/, transformers/, api/, enterprise/, ingestion/, query/, deployment/).
>
> **Target remote:** `https://github.com/robwestz/SieX__o` (note: double underscore). If repo does not exist or you cannot push, **stop after the local merge** — do NOT create a public repo on Robin's behalf.
>
> **Mode: SAFE.** Push to a feature branch named `feat/merge-siexo-graphify` only. Do NOT open a PR against `main`. Do NOT merge.
>
> **Deliverables (in order):**
> 1. Create `SiE_Xo_Graphify/` directory and copy/restructure both repos into it per the architecture doc.
> 2. Resolve obvious import conflicts. Where two files conflict and the call is non-obvious, leave a `# TODO(robin): merge decision` comment with both versions in a sibling file `*.conflict.md` — do not silently pick one.
> 3. Generate a wiki for the merged repo: walk every directory, produce `wiki/` with one markdown page per module, and a top-level `wiki/index.md`. Cross-link with `[[page-name]]` syntax.
> 4. Set up minimal CI (`.github/workflows/ci.yml`): lint + unit tests + build. Tests allowed to fail at this stage — pipeline scaffold only.
> 5. Write `MERGE_REPORT.md` summarizing: what was merged, what conflicts you flagged, what you skipped, what the next person needs to decide.
>
> **Critical constraints:**
> - Never edit files inside the source repos. Read-only.
> - Never run `git push --force`.
> - If stuck on architecture, write the open question in `MERGE_REPORT.md` and skip — do not invent.
>
> Robin reviews in the morning. Optimize for clarity and reversibility.
>
> ---
>
> **MODE B — BUILD (use this if pre-flight check found SiE_Xo essentially empty):**
>
> Treat `graphify-5/` as the foundation. Treat `COMBINED_ARCHITECTURE.md` as a roadmap, not as code to merge. Your job is to start building the SiE_Xo features ON TOP of graphify-5, on a feature branch.
>
> **Order of work (do not skip ahead):**
> 1. Create `SiE_Xo_Graphify/` directory at `C:\Virtuell hd\SiE_Xo\SiE_Xo_Graphify\` initialized as a Python package, with `graphify-5/` content copied (not moved) as `SiE_Xo_Graphify/core/graph/` so the source repo stays untouched.
> 2. Implement the "first commit" recommendation from `INTEGRATION_INTERFACE.md` — typically the smallest end-to-end working slice (1 file in → AST → graph → embedding → query out). Aim for ~200 lines plus one e2e test.
> 3. Stub directories for the unbuilt SiE_Xo features (transformers/, enterprise/, ingestion/, api/) with a `README.md` in each saying what's planned and a `TODO_ROADMAP.md` linking back to `INTEGRATION_INTERFACE.md`. Do NOT write the implementations yet — Robin decides scope tomorrow.
> 4. Set up minimal CI as in Mode A.
> 5. Write `MERGE_REPORT.md` (still call it that for consistency) summarizing: what you built, what you stubbed, what `INTEGRATION_INTERFACE.md` said you should NOT do, what Robin must decide next.
>
> Same hard constraints as Mode A: no source-repo edits, no force pushes, no public repo creation, ask-don't-invent on architecture decisions.

---

## Robin's morning checklist
1. Read `MERGE_REPORT.md`.
2. Inspect any `*.conflict.md` files.
3. If happy: push branch and open PR against `main`.
4. Then unleash Claude Opus on Phase 2 per `task_plan.md`.
