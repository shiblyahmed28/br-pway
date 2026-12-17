# Phase 14.3: Operations: backups, monitoring, upgrades, offline bundle

> Smart Inventory · Phase 14 — Production hardening and pilot · Previous: `phase-14-02-security-review.md` · Next: `phase-14-04-pilot-deployment.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 14.2 is built (see `TODO.md` → Done). Operators can back up, restore, monitor and upgrade safely — even without internet.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/DEPLOY.md
- docs/CONCEPT.md §3, §107 (business background)

## Task
1. Backups v2: nightly `pg_dump -Fc` + files + Keycloak realm export, encryption (age or gpg), retention 14/8/12, off-host copy hook; restore drill documented and timed.
2. Monitoring: health, Celery queue length, failed tasks, disk, certificate expiry, email failures → admin email alerts; optional Prometheus exporters (profile).
3. Log rotation; `make upgrade` (backup → load images → migrate → smoke → rollback steps); `deploy/scripts/offline-bundle.sh` (docker save + checksums).
4. Admin guide section in `docs/MANUALS.md` (operations).

**Do not touch:** high availability (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.

## Acceptance criteria
- [ ] Restore drill from yesterday's backup passes smoke and ledger-verify
- [ ] `make upgrade` from the previous tag works on a copy
- [ ] Offline bundle installs on a VM without internet (documented run)
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/DEPLOY.md`
- `docs/MANUALS.md` (operations)
- `TODO.md`: move "14.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(ops): 14.3 operations: backups, monitoring, upgrades, offline bundle` with footer `Refs: 14.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
