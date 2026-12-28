# Phase 3.4: Opening stock per SSAE/WAY (grid + Excel, approval, lock)

> Phase 3 Items and opening stock · Branch `feat/br-3.4-opening-stock` · Next: `phase-04-01-store-settings.md` · ★ use your strongest model and review carefully

## Context
Before go-live each SSAE/WAY enters its opening balance: on screen (list of all enabled items, enter qty per grade and unit rate) or from an Excel template; then approval and lock.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_items.md (workflow, rule 6–7)
- docs/mockup/theme.html#opening
- docs/DATABASE.md (openingsession/line)

## Task
1. Models `OpeningSession`, `OpeningLine` + migration. Services: `start_session(office)`, `save_lines(...)` (validates allowed pool, grade, qty ≥ 0, rate ≥ 0 when required, ft-in parsing), `submit`, approval via core approval engine chain `br.chain.opening` with BR resolvers (register resolvers `office_in_charge`, `sub_division`, `division`, `zone` in `br_org/approvals.py` — D-BR-012), `on_approved` → post ONE core opening document per office through core posting, then LOCKED.
2. Enforcement: if In-Charge enforcement for `OPENING` is off at the office, the chain starts at the next resolver.
3. Excel: `GET template.xlsx` (columns: item code, item name, pool, grade, qty, unit, unit rate; pre-filled with enabled items), `POST import` → row-level validation report, nothing saved on errors.
4. UI `features/br-store/OpeningStockPage.tsx`: stepper (Draft → Approval → Locked), tabs (On screen / Excel), pool filter, progress (filled/total), grid inputs (New, S/H, U/S, unit rate, attach), submit; approver view with approve/send back.
5. Tests: lock prevents edits; posting totals equal lines; scope; ft-in parsing; Excel row errors.

**UI rule:** Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n files `frontend/src/i18n/{bn,en}/br-*.json` (Bangla wording from the mockup).

## Do not touch
- Do not write balances directly; only core posting.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Cumilla opening stock approved → current stock shows the same quantities (test + screenshot)
- [ ] After lock, edits return 409
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/DATABASE.md
- docs/MANUALS.md
- TODO.md: move "3.4" to Done (and "4.1" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 3.4 Opening stock per SSAE/WAY (grid + Excel, approval, lock)` with footer `Refs: 3.4`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
