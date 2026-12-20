# Phase 4.1: Store settings: enforcement switches, issue limits, chains, work types

> Phase 4 Store work · Branch `feat/br-4.1-store-settings` · Next: `phase-04-02-direct-out-backend.md` · ★ use your strongest model and review carefully

## Context
The rules that make BR configurable without code: Store In-Charge enforcement and inspection enforcement (system default + per-office override per transaction type), issue limits with escalation tiers, approval chains per document type, who approves at AEN/SAEN office, work types.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_store.md (rules 1–2, Settings)
- docs/mockup/theme.html#settings (Enforcement, Issue limits, Approval chains)
- docs/DECISIONS.md D-BR-012

## Task
1. Models `OfficeEnforcement`, `IssueLimit`, `WorkType` + migration.
2. `br_store/policy.py`: `incharge_required(office, txn)`, `inspection_required(office, value)`, `limit_for(office, item, pool)`, `check_line(office, item, pool, qty, value, month_used)` → `{status: within|over, tier_resolvers: [...]}`, `chain_for(doc_type, office, amount)` (reads settings `br.chain.*`, inserts `office_in_charge` first when enforced). Pure functions with exhaustive unit tests.
3. `br.approver.subdiv` = aen|saen|either implemented in the `sub_division` resolver (1 user or any of 2).
4. API `/br/store-settings/` (enforcement defaults + office overrides, limits CRUD with copy-to-offices, chains, work types).
5. UI: settings page sections like the mockup (left section nav, Enforcement card with per-transaction toggles and overrides table, Issue limits table per office with copy, Approval chains with step chips and add/remove/reorder, Monthly return section placeholder filled in 6.3, OTP section linking 2.2 settings, Number series).
6. Seed: work types (অকেজো বদলী, মিসিং পূরণ, নিয়মিত রক্ষণাবেক্ষণ, জরুরি মেরামত, দুর্ঘটনা/রিলিফ, দাপ্তরিক ব্যবহার), Cumilla ERC limit 500/issue, 4000/month, tiers [×1 sub_division, ×3 division].
7. Every change audited with old/new values.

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
- [ ] policy unit tests cover: enforcement on/off/override, limit by item vs pool precedence, tiers, either-approver
- [ ] Settings UI screenshot
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/modules/br_store.md
- docs/API.md
- docs/DATABASE.md
- TODO.md: move "4.1" to Done (and "4.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 4.1 Store settings: enforcement switches, issue limits, chains, work types` with footer `Refs: 4.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
