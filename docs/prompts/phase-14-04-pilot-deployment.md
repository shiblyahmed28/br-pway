# Phase 14.4: Pilot deployment, UAT, manuals, v1.5.0

> Smart Inventory · Phase 14 — Production hardening and pilot · Previous: `phase-14-03-operations.md` · Next: `phase-14-05-django-lts-upgrade.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 14.3 is built (see `TODO.md` → Done). This step puts Smart Inventory into real use at the first client with signed UAT.

## ⚠️ Needs the human
- Client server access, client SMTP, AD/LDAP details (if any), UAT participants, the client's data files.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/DEPLOY.md
- docs/modules/settings_registry.md
- docs/REQUIREMENTS.md §10
- docs/CONCEPT.md §3, §106 (business background)

## Task
1. Deploy with the offline bundle or registry; TLS; secrets generated on the server.
2. Keycloak production realm, client SMTP, optional LDAP/AD federation (read-only), MFA policy per client.
3. Apply an industry profile; organization setup; masters + opening stock import with dry-run and a reconciliation report signed by the client.
4. UAT plan per role (bn/en), defect log, fixes, sign-off template; final user guide bn/en and quick reference cards per role (PDF); go-live checklist and 2-week hypercare plan.

**Do not touch:** second client rollout (repeat this step as a change request per client).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.
- Keycloak owns passwords. Never store, log or display a password.
- Client differences are settings/custom fields/templates/profiles — never `if client == …` code.

## Acceptance criteria
- [ ] Opening stock reconciliation equals the client's figures per warehouse
- [ ] UAT scenarios passed or waived in writing
- [ ] Manuals delivered
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/DEPLOY.md`
- `docs/MANUALS.md`
- `TODO.md`: move "14.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(ops): 14.4 pilot deployment, uat, manuals, v1.5.0` with footer `Refs: 14.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
