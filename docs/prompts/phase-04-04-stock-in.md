# Phase 4.4: Stock in variants with rate and attachments

> Phase 4 Store work · Branch `feat/br-4.4-stock-in` · Next: `phase-04-05-requisition-issue-return.md`

## Context
Receipts: against PR (PR lines arrive in 5.3 — build the hook now), from project/contract/section rehab (S A Return with source batch), recovered material linked to an issue, direct. Unit rate gives value; attachments required for procurement papers.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_store.md (rules 6–7)
- docs/mockup/theme.html#in
- docs/DATABASE.md (sourcebatch, recoverylink)

## Task
1. Models `SourceBatch`, `RecoveryLink` + migration.
2. Service `create_stock_in(office, kind, header, lines, attachments, actor)` with kind-specific validation; In-Charge enforcement `DIRECT_IN`; posting through core; `RECOVERED` links issue and clears its "recovery due" badge when total ≥ expected or SSAE closes it; `AGAINST_PR` calls a hook `br_purchase.hooks.on_receipt(lines)` (no-op until 5.3).
3. Recovery-due reminder: Celery beat daily → `br.recovery.due` after `br.recovery.remind_days` (default 3).
4. UI `features/br-store/StockInPage.tsx` per mockup (source big-radio, header fields per kind, lines table with qty/unit/rate/value, ft-in note, attachments boxes, submit).
5. Tests per kind; rate required setting; recovered link totals.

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
- [ ] Recovered 285 U/S ERCs against the demo issue → issue badge cleared (test)
- [ ] Screenshot
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/DATABASE.md
- docs/MANUALS.md
- TODO.md: move "4.4" to Done (and "4.5" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 4.4 Stock in variants with rate and attachments` with footer `Refs: 4.4`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
