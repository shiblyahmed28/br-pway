# Phase 14.2: Security review (OWASP ASVS L2)

> Smart Inventory · Phase 14 — Production hardening and pilot · Previous: `phase-14-01-performance.md` · Next: `phase-14-03-operations.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 14.1 is built (see `TODO.md` → Done). This step finds and fixes security weaknesses before real data arrives.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/STRUCTURE.md (cross-cutting)
- docs/modules/rbac.md
- docs/DECISIONS.md D-025
- docs/CONCEPT.md §98 (business background)

## Task
1. Threat model (STRIDE) for auth, posting, reports, integrations, files → `docs/security/threat-model.md`; ASVS L2 checklist with evidence per control → `docs/security/asvs.md`.
2. Authorization matrix and isolation suites must cover 100 % of URLs (CI fails on an uncovered URL).
3. OWASP ZAP baseline against the local stack; fix findings. Tighten CSP, cookie flags, rate limits.
4. Optional ClamAV scanning of uploads (compose profile `scan`). SBOM (CycloneDX) for backend and frontend; pip-audit / pnpm audit clean or justified.

**Do not touch:** external penetration test (client may commission).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.
- Keycloak owns passwords. Never store, log or display a password.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.

## Acceptance criteria
- [ ] Every URL in the authz matrix and isolation suites
- [ ] ZAP baseline: no unresolved high/medium
- [ ] SBOM generated
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/DECISIONS.md` for accepted risks
- `TODO.md`: move "14.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(ops): 14.2 security review (owasp asvs l2)` with footer `Refs: 14.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
