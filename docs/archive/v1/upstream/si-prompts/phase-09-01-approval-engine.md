# Phase 9.1: Generic approval engine (backend)

> Smart Inventory · Phase 9 — Approvals, requisitions and custody · Previous: `phase-08-08-phase8-manual-tests.md` · Next: `phase-09-02-approval-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 8.8 is built (see `TODO.md` → Done). This step builds one reusable approval engine for requisitions, transfers, adjustments, purchase documents, condemnation and gate passes.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/workflow.md
- docs/DECISIONS.md B11
- docs/CONCEPT.md §53 (business background)

## Task
1. Create `backend/apps/workflow/`: ApprovalWorkflow (document type, priority, conditions JSON: value ≥ X, category in, warehouse in, org unit in), ApprovalStep (order, mode ANY_ONE/ALL_REQUIRED/MIN_N_OF_M, n), step roles/users, special approver 'requester's org-unit head', ApprovalInstance (resolved approvers snapshot; re-resolve on assignment change by setting), ApprovalAction.
2. Service API: `start(document)`, `act(instance, actor, action, comment)`, document callbacks `on_approved/on_rejected/on_returned`; self-approval blocked unless `workflow.allow_self_approval`; delegation by setting (audited); reminders after N hours (beat).
3. No matching workflow → error unless `workflow.<doc>.auto_approve_if_no_rule`.
4. Replace the one-step approvals of adjustments (6.3) and transfers (6.5) with the engine (data migration keeps existing records).
5. API `/approval-workflows/`, `/approvals/inbox/`, `/approvals/{id}/act/`; events approval.requested / completed.

**Do not touch:** requisitions (9.3); screens (9.2); parallel branches / BPMN (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] MIN_2_OF_3 completes on the second distinct approver; the same approver twice counts once (test)
- [ ] Self-approval blocked (test)
- [ ] Out-of-scope approver gets 404
- [ ] Concurrent approve clicks → one transition (test)
- [ ] RETURN sends the document back to DRAFT with the comment
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 9.1")
- `docs/modules/workflow.md`
- `TODO.md`: move "9.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(workflow): 9.1 generic approval engine (backend)` with footer `Refs: 9.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
