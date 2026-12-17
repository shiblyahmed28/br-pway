# Phase 13.4: Industry profiles, advanced search, report subscriptions, group reports

> Smart Inventory · Phase 13 — Integration and customization · Previous: `phase-13-03-print-templates.md` · Next: `phase-13-05-sms.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 13.3 is built (see `TODO.md` → Done). Set up a new client in minutes with a profile, find anything with rich search, receive reports on schedule, and let group users see consolidated figures. A Bangladesh Railway profile is NOT part of this product (D-021).

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/integration.md
- docs/modules/settings_registry.md
- docs/DECISIONS.md D-002, D-021
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §91, §103 (business background)

## Task
1. Create `backend/apps/profiles/`: profile bundle format (YAML in repo): settings, roles, terminology, approval workflows, number series, statuses, reason codes, custom fields, report access, print templates, module flags.
2. Apply service: dry-run diff, idempotent apply, never overwrite admin-changed values (conflict report), records version. Bundles: `generic_company`, `government_office`.
3. Advanced search page: entity tabs, filters incl. custom fields, saved searches, export through the report engine.
4. Report subscriptions: daily/weekly/monthly, format, recipients (each gets only their scope).
5. Group reports: users with memberships in several organizations and the group permission see consolidated stock/valuation across those organizations only.
6. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** shared item catalogue across organizations (17.1); railway-specific profile (separate project).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- Client differences are settings/custom fields/templates/profiles — never `if client == …` code.

## Acceptance criteria
- [ ] Applying a profile twice changes nothing the second time (test)
- [ ] Admin-changed setting reported as conflict, not overwritten (test)
- [ ] Group report excludes organizations without permission (test)
- [ ] Subscription recipient out of scope gets only scoped data (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 13.4")
- `docs/modules/integration.md`
- `docs/modules/settings_registry.md`
- `TODO.md`: move "13.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(profiles): 13.4 industry profiles, advanced search, report subscriptions, group reports` with footer `Refs: 13.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
