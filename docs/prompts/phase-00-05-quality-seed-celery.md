# Phase 0.5: Celery, seed_demo framework, email smoke test, tooling

> Smart Inventory · Phase 0 — Foundation · Previous: `phase-00-04-frontend-shell.md` · Next: `/audit-phase 0` then `/phase-done 0` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 0.4 is built (see `TODO.md` → Done). This step makes background jobs, demo data seeding and the developer tools ready, and closes Phase 0.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/DECISIONS.md D-011
- docs/MANUALS.md (demo users)
- docs/CONCEPT.md §96 (business background)

## Task
1. `backend/config/celery.py`: real Celery app; worker and beat services healthy (`celery inspect ping` health check); task base class in `core/common/tasks.py` with JSON logging, retry policy and a `SYSTEM` actor convention (tasks take ids, never model instances).
2. Periodic task (beat, Asia/Dhaka): purge expired idempotency keys.
3. `python manage.py seed_demo` in `core/common/management/commands/`: framework where each app registers an idempotent seeder; options `--reset` (refuses unless DEBUG) and `--profile demo|test|large`. Seed now: the Keycloak users from `docs/MANUALS.md` in the dev realm (via a temporary admin call or realm import — passwords are the demo ones in MANUALS.md, users must change nothing in dev).
4. Email: Django email backend from env (Mailpit in dev); an integration test that sends a mail and reads it back through Mailpit's API.
5. Pre-commit: add ruff, black, prettier, eslint hooks to the gitleaks hook.
6. Make sure `README.md` Quick start works on a clean clone; fix commands if not.

**Do not touch:** notification engine (2.3); business seed data (added by later steps).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.

## Acceptance criteria
- [ ] Worker and beat healthy; the purge task runs on schedule (log line or test)
- [ ] `seed_demo` twice creates no duplicates (test)
- [ ] Test email visible in Mailpit (integration test)
- [ ] Clean clone → `make up migrate seed` → log in as `orgadmin` works (steps + output in the report)
- [ ] CI green
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`: confirm demo users
- `docs/DEPLOY.md`: reset command
- `TODO.md`: move "0.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(core): 0.5 celery, seed_demo framework, email smoke test, tooling` with footer `Refs: 0.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
