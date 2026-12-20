# Phase 15.4: AI evaluation set and model choice

> Smart Inventory · Phase 15 — AI and intelligence · Previous: `phase-15-03-llm-assistant.md` · Next: `/audit-phase 15` then `/phase-done 15` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 15.3 is built (see `TODO.md` → Done). This step measures the assistant honestly and chooses the smallest model that is good enough.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/ai.md
- docs/CONCEPT.md §104 (business background)

## Task
1. 200 questions (100 bn, 100 en) with expected values computed from the demo seed, including scope traps and write-request traps.
2. Runner storing AiEvalRun: value accuracy, citation correctness, refusal correctness, p95 latency on CPU; `make ai-eval` (real model), guardrail suite in CI with FakeLlm.
3. Thresholds: ≥ 85 % accuracy, 100 % scope and refusal correctness; otherwise try the next model size; record the choice as a D-entry.

**Do not touch:** fine-tuning (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- AI reads scope-filtered data and recommends; it never posts, approves, edits or deletes.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Guardrail suite green in CI
- [ ] Eval thresholds met with the chosen model (results in the report)
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 15.4")
- `docs/DECISIONS.md`: model choice
- `TODO.md`: move "15.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(ai): 15.4 ai evaluation set and model choice` with footer `Refs: 15.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
