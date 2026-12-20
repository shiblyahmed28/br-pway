# Phase 4.5: Requisitions (office and app), partial issue, return of unused items

> Phase 4 Store work · Branch `feat/br-4.5-requisition-issue-return` · Next: `phase-04-06-damage-pool-move.md`

## Context
Requisitions from the mobile app (requesters) or office: In-Charge approve / send back / forward up / reject with partial quantities; store keeper issues partial or full; nominated collector; collection confirmed by OTP; return of unused items against the issue.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_store.md
- docs/mockup/theme.html#reqs and #returns
- docs/upstream (core workflow: requisitions, entitlements)

## Task
1. Extend core requisitions with BR info (reuse `BrIssueInfo`-like profile `BrReqInfo`: gang, work type, line side, km, collector employee, via APP/OFFICE). Migration.
2. Services: approve with quantities (≤ asked, ≤ available unless backorder allowed), send back, forward up (to sub_division), reject; issue (partial/full, splits remaining as open), `mark_ready` → event `br.req.ready` (SMS to requester), `collect` with OTP purpose REQ_COLLECT (to requester or collector mobile), return unused (`create_return(issue_line, qty, grade_back, reason)`).
3. Entitlement (core): show remaining entitlement on approval if configured; no new rules.
4. API rows 4.5. UI: `RequisitionsPage.tsx` (tabs with counts, filters, list + detail panel with timeline, qty edits, actions, shortage → transfer request shortcut), `ReturnsPage.tsx` tab 1 (return unused).
5. Tests: partial approve/issue; collector OTP; return limits; scope.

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
- [ ] Requester → approve 12 of 20 → issue → collect with OTP → return 2 (integration test)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/DATABASE.md
- docs/MANUALS.md
- TODO.md: move "4.5" to Done (and "4.6" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 4.5 Requisitions (office and app), partial issue, return of unused items` with footer `Refs: 4.5`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
