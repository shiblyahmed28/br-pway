# Phase 0.1: Repo scaffold, Docker Compose, Makefile, CI

> Smart Inventory · Phase 0 — Foundation · Previous: none · Next: `phase-00-02-backend-core.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Nothing is built yet; the repo holds docs only. This step creates the runnable skeleton: Docker Compose with every service, a Makefile and CI. No business code.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/DEPLOY.md (services, ports, env vars)
- .env.example
- docs/DECISIONS.md D-003, D-019, D-025
- docs/CONCEPT.md §3, §4 (business background)

## Task
1. Create `docker-compose.yml` with services: `postgres` (18, volume `pgdata`, init script creating databases `smart_inventory` and `keycloak`), `redis` (7), `keycloak` (26.x, dev mode now, own DB, port `127.0.0.1:8081`), `backend` (Python 3.13 image; placeholder Django-less HTTP health server is fine), `worker`, `beat` (placeholders that start and stay healthy), `frontend` (Node 26 build stage → static files), `nginx` (port `127.0.0.1:8080`, routes `/` → frontend, `/api/` → backend, `/auth/` → keycloak), `mailpit` (profile `dev`, port 8025). Pin every image tag (no `latest`); health checks on every service; one internal network.
2. Create `deploy/nginx/dev.conf` and `deploy/postgres/init.sql`.
3. Create `Makefile` with targets: help, up, down, ps, logs (s=<service>), build, migrate, makemigrations, migrate-check, seed, shell, dbshell, check, test, e2e, fmt, lint, schema, backup (placeholder). `make help` lists them.
4. Keep `.env.example` as provided (add variables only if needed, with dummy values); compose reads `.env`.
5. Create `.github/workflows/ci.yml` with backend and frontend jobs (they may run empty suites now) and a `gitleaks` job; keep `.github/copilot-instructions.md` unchanged.
6. Create `.pre-commit-config.yaml` with gitleaks (ruff/black/prettier are added in 0.2–0.4).
7. Create `docs/DEPENDENCIES.md`: each third-party component, version, licence.
8. Update README Quick start only if a command changed.

**Do not touch:** Django project content (0.2); React app content (0.4); Keycloak realm configuration (0.3); production compose (8.7).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.

## Acceptance criteria
- [ ] `make up` brings every container to healthy within 3 minutes on a clean machine (`make ps` output in the report)
- [ ] `curl -f http://localhost:8080/` and `curl -f http://localhost:8080/api/health/live` return 200; `/auth/` reaches Keycloak
- [ ] `make down -v && make up` works from a clean state
- [ ] `git check-ignore .env` prints `.env`; gitleaks finds nothing
- [ ] CI workflow runs (on push, or locally with `act` if there is no remote) and passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/DEPLOY.md`: final ports/services if they differ
- `docs/STRUCTURE.md` folder map if anything moved
- `docs/DECISIONS.md`: D-026 for the Python/Node package tools you chose (uv + pnpm recommended)
- `TODO.md`: move "0.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(repo): 0.1 repo scaffold, docker compose, makefile, ci` with footer `Refs: 0.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
