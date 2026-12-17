# Phase 9.6: Custody of returnable items

> Smart Inventory · Phase 9 — Approvals, requisitions and custody · Previous: `phase-09-05-requisitions-ui.md` · Next: `phase-09-07-phase9-manual-tests.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 9.5 is built (see `TODO.md` → Done). Know who holds which returnable item, get it back on time, and handle losses formally. Module flag `custody`.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/workflow.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §49, §47 (business background)

## Task
1. CustodyRecord opened automatically on ISSUE of a returnable item/unit (due date default per item type setting); closed by RETURN (with inspection); partial return for quantity items; custody transfer between persons (approval optional).
2. Overdue task → notifications to the holder and the store; write-off of lost custody through the approval engine → ADJUSTMENT reason LOST.
3. Clearance API `/custody/clearance/?employee=` for HR exit.
4. Screens: custody register, My custody, employee detail tab; reports outstanding and overdue custody.
5. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** HR integration (13.2 calls the clearance API).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Issuing a returnable unit opens custody; returning closes it (test)
- [ ] Write-off requires approval and posts ADJUSTMENT
- [ ] Clearance API lists outstanding items
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 9.6")
- `docs/modules/workflow.md`
- `TODO.md`: move "9.6" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(workflow): 9.6 custody of returnable items` with footer `Refs: 9.6`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
