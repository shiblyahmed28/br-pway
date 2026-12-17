# Phase 9.3: Requisitions and entitlements (backend)

> Smart Inventory · Phase 9 — Approvals, requisitions and custody · Previous: `phase-09-02-approval-ui.md` · Next: `phase-09-04-requisition-issue.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 9.2 is built (see `TODO.md` → Done). Staff request items from a store; the system checks entitlements and routes the request through the approval engine.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/workflow.md (state diagram)
- docs/DECISIONS.md B10
- docs/CONCEPT.md §52 (business background)

## Task
1. Requisition + lines (item, qty in issue UOM, purpose, required-by date), requester, org unit, store (warehouse), priority, attachments; lifecycle per the module doc with action endpoints and If-Match versions.
2. EntitlementRule (who: role/designation/org unit/employee; what: item/category; qty per day/month/quarter/year; mode WARN/BLOCK/EXTRA_APPROVAL), consumption counted from issued qty; evaluated at submit.
3. Visibility: requester sees own; approvers what they must act on; store users requisitions for their warehouses; `workflow.requisition.view_all` for all in scope.
4. Availability preview per line (informational). API `/requisitions/` (+ submit, cancel), `/entitlements/`. Events requisition.submitted / approved / rejected.

**Do not touch:** reservation and issue (9.4); screens (9.5).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.

## Acceptance criteria
- [ ] BLOCK stops submit; EXTRA_APPROVAL adds a step (tests)
- [ ] Requester cannot see others' requisitions without permission (404)
- [ ] Stale version → 412
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 9.3")
- `docs/modules/workflow.md`
- `TODO.md`: move "9.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(workflow): 9.3 requisitions and entitlements (backend)` with footer `Refs: 9.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
