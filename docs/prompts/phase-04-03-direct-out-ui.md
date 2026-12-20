# Phase 4.3: Direct stock out wizard (UI)

> Phase 4 Store work · Branch `feat/br-4.3-direct-out-ui` · Next: `phase-04-04-stock-in.md`

## Context
The 4-step wizard exactly like `theme.html#out`: receiver, items & qty (live stock, barcode button, limit warning), work details, check & issue with OTP; success modal with challan/gate pass print.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#out (all sections, OTP modal, success modal)
- docs/API.md (4.2)

## Task
1. `features/br-store/DirectOutPage.tsx` + components `ReceiverSection`, `LineEditor` (item select with search by bn/en/code/barcode, pool and grade selects limited to item's allowed pools, live available chip, qty input with ft-in support), `LimitBanner`, `WorkSection` (work type, Up/Down/Yard multi-toggle, km from/to, description prefilled from template, recovered-material toggle + expected qty), `ReviewSection` (table with approval chips per line), `OtpModal`, `DoneModal` (challan print link, gate pass, done).
2. Draft autosave; keyboard-friendly; big buttons; works at 1366×768.
3. Store keeper with enforcement on sees "Send for approval" instead of OTP.
4. Menu entry (দৈনন্দিন কাজ → সরাসরি স্টক আউট) and dashboard tile link.
5. E2E (Playwright, as SI uses): SK-CML direct out within limit → OTP from Mailpit test helper → challan number shown.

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
- [ ] E2E passes
- [ ] Screenshots of each step
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md (TC-STORE direct out)
- TODO.md: move "4.3" to Done (and "4.4" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 4.3 Direct stock out wizard (UI)` with footer `Refs: 4.3`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
