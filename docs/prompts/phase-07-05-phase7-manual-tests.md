# Phase 7.5: Phase 7 manual tests and docs check

> Smart Inventory · Phase 7 — Barcode, QR and scanning · Previous: `phase-07-04-mass-scan-pwa.md` · Next: `/audit-phase 7` then `/phase-done 7` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 7.4 is built (see `TODO.md` → Done). This step verifies labels and scanning by hand, including with a real USB scanner and a phone if available.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/MANUALS.md
- docs/modules/identification.md
- docs/CONCEPT.md §33 (business background)

## Task
1. Add `### Labels and scanning` test cases (TC-SCN-NN) incl. phone camera and USB scanner steps (mark 'needs device').
2. Run, log, fix BUG rows.
3. Fix doc drift; regenerate `docs/openapi.yaml`.

**Do not touch:** new features.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Every 7.x screen and rule has a test case
- [ ] All PASS or have a fixed BUG row (device steps may be 'not run' with reason)
- [ ] Docs match the code
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`
- `TODO.md`: move "7.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(docs): 7.5 phase 7 manual tests and docs check` with footer `Refs: 7.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
