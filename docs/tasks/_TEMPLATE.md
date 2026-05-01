# T## — <short imperative title>

> **Status:** pending
> **Quality bar:** [_QUALITY_BAR.md](_QUALITY_BAR.md) — applies in full
> **Owner agent (impl):** sonnet (general-purpose)
> **Owner agent (eval):** sonnet (general-purpose) — read-only review
> **Estimated complexity:** S | M | L
> **Depends on:** T## | T## | none
> **Worktree:** isolated git worktree per round

---

## Goal

One paragraph. What does this task deliver from the user's point of view?

## DoD (Definition of Done)

1. <concrete outcome>
2. <concrete outcome>
3. <concrete outcome>

## Acceptance rubric (objective)

The evaluator passes the task only if **every** line below is true.

- [ ] `pytest <relevant tests> -q` exits 0 with >= N tests passing.
- [ ] `ruff check <touched paths>` exits 0.
- [ ] `python -c "<smoke import or run>"` exits 0.
- [ ] <task-specific assertions>
- [ ] All applicable boxes in `_QUALITY_BAR.md` ticked.

## Files this task may create or modify

- `<path>` — purpose

## Files this task MUST NOT touch

- `graphify-5/**`, `inaktuella/**`, `tests copy/**`
- Anything outside the list above

## Constraints

- <constraint>

## Hints (non-binding)

- <hint>

## Eval feedback log

(Evaluator appends rounds here.)
