# Phase 14.5: Upgrade to Django 6.2 LTS

> Smart Inventory · Phase 14 — Production hardening and pilot · Previous: `phase-14-04-pilot-deployment.md` · Next: `/audit-phase 14` then `/phase-done 14` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 14.4 is built (see `TODO.md` → Done). Run only after Django 6.2 LTS and its first patch release are out (April 2027 or later); otherwise mark it DEFERRED in TODO.md. Moves to the long-term-support line (security fixes to 2030).

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/DECISIONS.md D-003
- docs/CONCEPT.md §3 (business background)

## Task
1. Upgrade Django, DRF and plugins to versions supporting 6.2.
2. Run tests with `-W error::DeprecationWarning`; fix deprecations.
3. Full e2e and a performance smoke against the 14.1 numbers.
4. Update D-003 and `docs/DEPENDENCIES.md`.

**Do not touch:** other major upgrades unless 6.2 requires them.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Whole suite green with deprecation warnings as errors
- [ ] No p95 regression above 10 %
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/DECISIONS.md`
- `TODO.md`: move "14.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(ops): 14.5 upgrade to django 6.2 lts` with footer `Refs: 14.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
