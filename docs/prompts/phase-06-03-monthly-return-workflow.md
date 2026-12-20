# Phase 6.3: Monthly return workflow and screens

> Phase 6 Documents and reports · Branch `feat/br-6.3-monthly-return-workflow` · Next: `phase-06-04-reports-stock.md`

## Context
Auto draft on day 1, reminders, SK check, SSAE submit, lock, auto-send PDF+XLSX to scope roles, not-submitted flag on due date, re-open with DEN approval; SSAE view and monitoring list like the mockup.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_reports.md (workflow, settings)
- docs/mockup/theme.html#monthly (SSAE and DEN views)

## Task
1. Model `MonthlyReturn` + migration.
2. Celery beat: draft job (day `br.return.draft_day` 06:00 Dhaka) per active SSAE/WAY; reminder job daily; due-date sweep (status NOT_SUBMITTED + send flagged).
3. Services check/submit/lock (period lock validator rejecting back-dated postings for locked office-months — via core hook if present; otherwise BR validation in all BR posting paths and UPSTREAM CR for core paths), reopen request/approve (DEN chain).
4. Send: email with attachments to scope monitoring roles + in-app; record `sent_to`.
5. UI `MonthlyReturnPage.tsx` (SSAE: stepper, due card with days left, recipients chips, pool tabs, embedded PDF preview, Excel/PDF/Submit; monitoring: list by office with status chips, view/download, Remind).
6. Settings section in master settings (due day, draft day, reminders, lock, send-not-submitted).
7. Tests: lock blocks back-dated posting; recipients set; not-submitted flagged.

**UI rule:** Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n files `frontend/src/i18n/{bn,en}/br-*.json` (Bangla wording from the mockup).

## Do not touch
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Submit → Mailpit shows emails with PDF+XLSX to AEN-CML, SAEN-CML, DEN1-CTG, CE-E, ADG-INFRA (screenshot)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/DATABASE.md
- docs/MANUALS.md
- TODO.md: move "6.3" to Done (and "6.4" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 6.3 Monthly return workflow and screens` with footer `Refs: 6.3`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
