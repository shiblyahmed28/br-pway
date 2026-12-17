# Phase 9.2: Screens: approvals inbox, timeline, chain designer

> Smart Inventory · Phase 9 — Approvals, requisitions and custody · Previous: `phase-09-01-approval-engine.md` · Next: `phase-09-03-requisitions-entitlements.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 9.1 is built (see `TODO.md` → Done). This step builds the approval screens.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/workflow.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §53 (business background)

## Task
1. `components/ApprovalTimeline` (like the Approvals card in `theme.html#requisition`) used on every document detail.
2. Approvals inbox (filter by document type), approve/reject/return with comment.
3. Chain designer: steps table, modes, approvers, conditions, preview 'who would approve this sample document'.
4. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** .

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.

## Acceptance criteria
- [ ] Playwright: a two-step adjustment approval by two different users
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/modules/workflow.md`: Screens
- `TODO.md`: move "9.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(workflow): 9.2 screens: approvals inbox, timeline, chain designer` with footer `Refs: 9.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
