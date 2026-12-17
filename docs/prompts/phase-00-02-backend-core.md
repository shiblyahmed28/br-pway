# Phase 0.2: Backend skeleton and shared core

> Smart Inventory · Phase 0 — Foundation · Previous: `phase-00-01-scaffold-docker.md` · Next: `phase-00-03-keycloak-identity.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 0.1 is built (see `TODO.md` → Done). This step creates the Django project and `backend/core/common/`: the base models, API conventions, error envelope, idempotency, events and encryption that every module reuses.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/API.md §1–§3 (conventions, error envelope, permission order)
- docs/DATABASE.md §1 (conventions)
- docs/DECISIONS.md D-005, D-006
- docs/CONCEPT.md §4, §5, §93, §94, §95, §99 (business background)

## Task
1. Create `backend/` Django 6.1 project: `config/settings/{base,dev,test,prod}.py` (django-environ; `TIME_ZONE='Asia/Dhaka'`, `USE_TZ=True`, `LANGUAGES` en/bn), `config/urls.py`, `config/celery.py` (stub), `pyproject.toml` with ruff, black, mypy (django-stubs), pytest, import-linter config.
2. Create `backend/core/common/` with: `BaseModel` (UUIDv7 pk via Postgres `uuidv7()` db_default, created_at/updated_at, created_by/updated_by), `OrgOwnedModel` (organization FK is added in 1.1 — define the abstract field now pointing to a swappable setting or add it in 1.1 with a migration), `SoftDeleteModel` (is_active, deactivated_at/by), `VersionedModel` (version + If-Match helper).
3. In `core/common/api/`: DRF settings with **deny-all default permission**, cursor and page pagination classes, filter backends, exception handler that returns the error envelope in `docs/API.md` §2 (message in request language + the other language), Decimal rendered as string.
4. In `core/common/idempotency.py`: `IdempotencyKey` model + `@idempotent` decorator for POST actions (store request hash + response, 7-day TTL, 409 `idempotency_conflict` on mismatch).
5. Request-id middleware (`X-Request-Id`), JSON logging, `/api/health/live` and `/api/health/ready` (db + redis).
6. `core/common/events.py`: publish/subscribe dispatched with `transaction.on_commit`. `core/common/crypto.py`: `EncryptedTextField` (MultiFernet from `FIELD_ENCRYPTION_KEY`). `core/common/adapters.py`: base adapter + registry chosen by setting.
7. drf-spectacular at `/api/schema/` and Swagger UI at `/api/docs/` (dev only); `make schema` writes `docs/openapi.yaml`.
8. import-linter contract: `core` must not import `apps`. Wire ruff, black, mypy, import-linter and pytest into `make check`.
9. Replace the backend placeholder container with gunicorn running this project.

**Do not touch:** authentication (0.3); organizations (1.1); any business app.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- Quantities `NUMERIC(18,6)`, money `NUMERIC(20,6)`, JSON decimals as strings; never `float`.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.

## Acceptance criteria
- [ ] Health endpoints return 200 through nginx; `/api/health/ready` returns 503 when Redis is stopped
- [ ] Error envelope for 400/404/409/422/500 matches `docs/API.md` §2 (tests with DEBUG off)
- [ ] Idempotency tests: replay returns identical status+body; different body same key → 409; expired key usable again
- [ ] UUIDv7 keys sort by creation time (test); decimals serialize as strings with 6 dp
- [ ] `docs/openapi.yaml` generated and committed; `make migrate-check` (migrate from zero) passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 0.2")
- `docs/API.md`: confirm conventions as implemented
- `docs/STRUCTURE.md`: `core/common` contents
- `TODO.md`: move "0.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(core): 0.2 backend skeleton and shared core` with footer `Refs: 0.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
