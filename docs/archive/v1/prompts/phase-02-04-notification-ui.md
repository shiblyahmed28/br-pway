# Phase 2.4: Notification matrix, templates, delivery log and bell (UI)

> Phase 2 Comms, OTP and notifications · Branch `feat/br-2.4-notification-ui` · Next: `phase-03-01-br-item-attributes.md`

## Context
Screens for 2.3: the matrix table like `theme.html#settings` (Notifications card), templates editor with preview, delivery log with resend, bell drawer.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#settings (Notifications section) and the bell drawer
- docs/API.md (2.3 rows)

## Task
1. `features/br-comms/NotificationMatrixPage.tsx`: grouped by module, rows events (bn/en name), columns per recipient kind with channel toggles (In-app/SMS/Email/Push), SMS provider indicator ("Mock (demo)"), save with audit note.
2. `TemplatesPage.tsx`: event → channel → language editor (textarea with variable list), live preview with sample context, SMS segment counter.
3. `DeliveriesPage.tsx`: filters (event, channel, status, date), detail drawer, Resend.
4. Bell: `layouts/br/BellDrawer.tsx` with unread count polling (or SSE if SI has it), mark all read, item click navigates to the document.
5. Add these pages under Master settings (Admin) in the menu registry.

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
- [ ] Screenshots of matrix, template preview, delivery log, bell
- [ ] Manual test TC-COMMS-0x added and run
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md
- TODO.md: move "2.4" to Done (and "3.1" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 2.4 Notification matrix, templates, delivery log and bell (UI)` with footer `Refs: 2.4`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
