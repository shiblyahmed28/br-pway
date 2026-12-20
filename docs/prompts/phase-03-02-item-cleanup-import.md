# Phase 3.2: Clean up and import the pilot item list

> Phase 3 Items and opening stock · Branch `feat/br-3.2-item-cleanup-import` · Next: `phase-03-03-item-master-ui.md`

## Context
`docs/data/items-526-raw.tsv` has 526 rows (item, category, condition) with duplicates, spelling variants and broken Unicode. Same item appears in several categories (pools). Produce one unique item master with allowed pools, approved by the Admin before import.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/data/items-526-raw.tsv
- docs/modules/br_items.md (rules 1, 5)
- docs/DATABASE.md (cleanupbatch/row)

## Task
1. `br_items/cleanup/normalize.py`: NFC normalise; collapse spaces; unify hyphen/dash variants and `পাঃ - এ` → `পাঃ এ`; ষ্ট/স্ট, ইলাস্টিক/ইলাষ্টিক and other listed variant pairs (table in the module); fix broken sequences `ফসি প্লটে` → `ফিস প্লেট`; strip duplicated name halves (`X X` where both halves are equal); remove trailing condition text in names (`(S/H)` inside the name → condition). Unit tests with at least 20 real rows.
2. Map category text → pool code (ইমপ্রেস স্টক→IMP, এস এ রির্টান ষ্টক→SAR, কনজিউমেবল ষ্টক→CON, পেটি ষ্টক→PET, রিলিফ ট্রেন ষ্টক→RLF) and condition → grade (`(New)`→NEW, `(S/H)`→SH, `(U/S)`→US, `[NULL]`→NEW + flag).
3. Extract attributes: gauge (এমজি/বিজি/ডিজি, MG/BG/DG), rail section (৫০/৬০ পাঃ আর/৭৫ পাঃ আর/৭৫ পাঃ এ/৯০ পাঃ এ/BS/ISR), unit guess (রেল→ফুট; তেল→লিটার; set items→সেট; else টা).
4. Models `CleanupBatch`, `CleanupRow` + migration; command `item_cleanup --file docs/data/items-526-raw.tsv` creates a batch with suggested groups (same normalised name → one item, pools = union).
5. Review UI `features/br-items/CleanupPage.tsx`: groups with raw variants, suggested name/code/pools/unit, decision (NEW / MERGE into existing / SKIP), edit name; Approve batch → creates core items + BR profiles via services; export mapping sheet (xlsx) to `docs/data/item-mapping.xlsx` path for the human.
6. Seed step uses the approved mapping fixture `br_items/fixtures/items_clean.json` (generate it from the approved batch with a command `export_clean_items`).

**UI rule:** Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n files `frontend/src/i18n/{bn,en}/br-*.json` (Bangla wording from the mockup).

## Do not touch
- Never import without an approved batch.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Report shows: raw rows, groups, final unique items, flagged rows
- [ ] Approved batch creates items with allowed pools (counts in report)
- [ ] normaliser tests pass
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/modules/br_items.md (variant table)
- docs/MANUALS.md
- TODO.md: move "3.2" to Done (and "3.3" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 3.2 Clean up and import the pilot item list` with footer `Refs: 3.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
