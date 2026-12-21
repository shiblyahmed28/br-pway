# Phase 8.7: v1.0.0: demo data, demo script, VM deployment

> Smart Inventory · Phase 8 — Dashboards, reports and v1.0 release · Previous: `phase-08-06-snapshots-search.md` · Next: `phase-08-08-phase8-manual-tests.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 8.6 is built (see `TODO.md` → Done). This step ships v1.0.0: a complete, presentable core inventory system on the demo VM, with the demo story working end to end.

## ⚠️ Needs the human
- VM address, SSH access and the demo sub-domain (REQUIREMENTS Q1); confirmation that the host Nginx may get a new server block. Do the local parts first if these are not available yet.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/REQUIREMENTS.md §2 (demo story)
- docs/DEPLOY.md
- docs/MANUALS.md
- docs/CONCEPT.md §3, §107 (business background)

## Task
1. `seed_demo --profile demo`: two organizations, WH-A/B/C with location trees, the users and assignments in MANUALS.md, ~1,000 items (bn/en), three months of realistic movements, transfers, returns, adjustments, snapshots — telling the demo story in REQUIREMENTS §2.
2. `docker-compose.prod.yml`: gunicorn workers, no dev services, restart policies, resource limits, pinned images, Keycloak `start --optimized`, secure cookies, CSP; app nginx bound to `127.0.0.1:8088`.
3. `deploy/scripts/backup.sh`, `restore.sh`, `smoke.sh`; host Nginx server block template in `docs/DEPLOY.md`.
4. Write the demo script in `docs/MANUALS.md` (click path for every REQUIREMENTS §2 step not marked v1.4; for steps 6–7 show a plain stock out instead).
5. Deploy to the VM (if access given) and run the smoke script; otherwise run the prod compose locally and document the pending VM step.
6. Prepare the `v1.0.0` CHANGELOG section (moved at phase close).

**Do not touch:** production hardening (14.x); client deployment (14.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.
- Keycloak owns passwords. Never store, log or display a password.

## Acceptance criteria
- [ ] Demo seed runs from an empty DB in < 10 min and passes `make ledger-verify`
- [ ] Restoring a backup into a fresh stack passes the smoke test
- [ ] Security headers present (`curl -I` output)
- [ ] Every v1.0 demo-story step works on the prod-like stack (Playwright demo spec)
- [ ] VM deployed over HTTPS, or documented as waiting for access
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`: demo script
- `docs/DEPLOY.md`: VM values
- `TODO.md`: move "8.7" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(release): 8.7 v1.0.0: demo data, demo script, vm deployment` with footer `Refs: 8.7`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
