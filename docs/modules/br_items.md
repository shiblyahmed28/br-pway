# Module: BR items, pools, grades and opening stock

Backend app: `backend/apps/br_items/` · Frontend: `frontend/src/features/br-items/` · Built in: Phase 3 · Status: see TODO.md

## Purpose
Adds BR attributes to core items: gauge, rail section, allowed pools, sanction scale (default plus per-office override), reorder level per pool (default plus per-office override), specification and procurement attachments. It also provides the clean-up tool that turns the 526-row pilot list into one unique item master, and per-office opening stock (on-screen grid or Excel) with approval and lock.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.items.manage` | item master, clean-up, reorder, sanction (Admin / HQ store cell) |
| `br.items.view` | the item list and item card, read only (Store Keeper and Store In-Charge; decided 2026-12-26) |
| `br.opening.enter` | enter opening stock (SK, SSAE) |
| `br.opening.approve` | approve / lock opening stock (SSAE when enforced, AEN/SAEN; DEN when the chain names the division) |

## Entities
BrItemProfile, ItemOfficeSetting, ReorderLevel, CleanupBatch/Row, OpeningSession/Line. Pools and grades are core tables (SI-CR-01). Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> SUBMITTED: SK/SSAE submit
  SUBMITTED --> DRAFT: send back
  SUBMITTED --> APPROVED: approval chain br.chain.opening
  APPROVED --> LOCKED: posts one core opening document per office
  LOCKED --> [*]
```

## Business rules
1. Item codes come from the number series `br.item_code` (`PW-{GROUP}-{#####}`, five digits as core makes them; D-BR-048 (5)). Names must be unique after normalisation (spaces, hyphens, ষ্ট/স্ট, ই/ঈ variants and the broken ফসি প্লটে → ফিস প্লেট).
2. Pools seeded: IMP Imprest, SAR S A Return, CON Consumable, PET Petty, RLF Relief Train. Grades seeded: NEW, SH, US. An item can only be stocked in its allowed pools. An imported item always gets SAR too, so that old material can come back (D-BR-100).
3. Sanction scale = authorised maximum holding (Q1). The office value overrides the default. The current stock page warns when stock is above it.
4. Reorder level resolution: office+pool, then default+pool, then none. Dropping below it emits `br.stock.below_reorder` once per crossing.
5. Clean-up: rows with the same normalised key and condition become one item with several pools. Rows with condition `[NULL]` get grade NEW and are flagged. Nothing is imported until the Admin approves the mapping.
6. Opening stock: one session per office. Lines are item × pool × grade × qty × unit rate. Excel import validates every row and shows errors per row. Approval posts one core opening document. After lock the session is read-only and transactions are allowed.
7. Units with display format `ft-in` accept inputs like `712'-0"` or `712.5` and show `712′-6″`.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Item master list + drawer | /br/items | theme.html#items | core items + /br/items/{id}/profile/ |
| Item clean-up review | /br/items/cleanup | (table + decision column) | /br/item-cleanup/ |
| Opening stock (grid / Excel tabs, stepper) | /br/opening | theme.html#opening | /br/opening/{office}/ |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.chain.opening` | `[office_in_charge, sub_division]` | approval chain |
| `br.stock.over_sanction_warn` | true | warn above sanction scale |
| `br.opening.location` | empty | full code of the location that receives the opening stock; empty or not found in a store: the store's receiving place |
| `br.opening.rate_required` | false | a unit rate is required on every opening line (BR will give real rates, Q3) |

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.opening.submitted` | approver |
| `br.opening.locked` | SSAE, SK, AEN/SAEN |
| `br.stock.below_reorder` | SSAE, SK, AEN/SAEN (matrix) |

## Built in 3.1
- Models `BrItemProfile`, `ItemOfficeSetting`, `ReorderLevel`, `ReorderCrossing` (migration `0001`); D-BR-023.
- `services.ensure_masters` seeds the 5 pools, 3 grades and 8 units (ফুট has display format `ft-in`) through core services; seed step `item_masters` (order 15).
- Allowed pools: core `ItemPool`; posting into another pool fails with `pool_not_allowed` (bn and en).
- `selectors.reorder_level(item, pool, office)` (office, then default, then none) and `selectors.sanction_scale(item, office)` (office, then item default).
- `services.check_reorder` runs after every posting (core `inventory.posted` event) and emits `br.stock.below_reorder` once per crossing.
- API: `/br/items/{id}/profile/`, `/office-settings/`, `/reorder-levels/` (docs/API.md). Item attachments (procurement documents, drawings) use core's files with owner type `masterdata.item`; nothing new is built.
- Not built here (later prompts): the over-sanction warning on the stock page (4.x). The screens and opening stock arrived in 3.2 to 3.4.

## Built in 3.2: clean-up of the pilot list
Source `docs/data/items-526-raw.tsv` (526 rows: slno, item, category, condition). Result of the rules: **335 unique items**, 30 flagged rows (the 31 `[NULL]` conditions, one of which has its condition in the name). Command `item_cleanup --file <tsv> [--export <xlsx>]` makes a draft batch and prints the report; `/br/items/cleanup` reviews it; Approve creates the items (`approve_batch`, all or nothing). `export_clean_items` writes `fixtures/items_clean.json`, which the seed step `items_clean` imports (skipped when `BR_SEED_ITEMS` is false).

Variant table (`cleanup/normalize.py`, applied in this order after NFC, one space and one hyphen kind):
| Source | Kept |
|---|---|
| `ফসি প্লটে` (broken sequence) | `ফিস প্লেট` |
| `ফিসপ্লেট` | `ফিস প্লেট` |
| `ডগস্পাইকস` | `ডগ স্পাইকস` |
| `কাটপিছ` | `কাট পিছ` |
| `স্লীপার` | `স্লিপার` |
| `স্প্রীং` | `স্প্রিং` |
| `ষ্ট` (ইলাষ্টিক, ষ্টক) | `স্ট` |
| `পাঃ - এ`, `পাঃ -আর`, `৭৫পাঃ` | `পাঃ এ`, `পাঃ আর`, `৭৫ পাঃ` |
| `( ১:১২)`, `এ(`, `১:৮১/২`, `৬”ডায়া` | `(১:১২)`, `এ (`, `১:৮ ১/২`, `৬” ডায়া` |
| `(S/H)`, `(U/S)`, `(New)` at the end of a name | removed from the name, kept as the grade |
| `X X` (both halves equal) | `X` |

Pool from category: ইমপ্রেস স্টক IMP, এস এ রিটার্ন (রির্টান) স্টক SAR, কনজিউমেবল CON, পেটি PET, রিলিফ ট্রেন RLF; any other category is flagged `unknown_pool`. Grade from condition: (New) NEW, (S/H) SH, (U/S) US, `[NULL]` NEW and flagged. Gauge from এমজি / বিজি / ডিজি (ডিজি-এমজি is DG); rail section `50`, `60R`, `75R`, `75A`, `90A`, `BS`, `ISR` (a name with two sections is left empty); unit: `রেল <section>` FT, তেল LITRE, সেট SET, else NOS.

Look-alikes (D-BR-104): each group of the detail answer has `similar`, the names of the batch with the same numbers, section and gauge and nearly the same letters. The screen shows them as a hint; nothing is merged by it.

Rules of the review: a name that already exists as an item is suggested as MERGE (pools are added, the spellings go to the legacy names); a NEW group with no pool blocks the approval; an approved batch is read-only. API: `/br/item-cleanup/` (GET list, POST upload), `/{id}/`, `/{id}/groups/{gid}/` (PATCH), `/{id}/approve/`, `/{id}/export/` (xlsx), all `br.items.manage` with an organization-wide scope (docs/API.md). Left out here: choosing a merge target other than the suggested one, English names, the item master screen (3.3).

## Built in 3.3: the item master screen
`/br/items` (Administration > Item master, `br.items.manage`): KPI cards (items, with allowed categories, with sanction scale, with papers), filters (search, stock category, gauge), the list with pool chips in the mockup's category colours and an item drawer. The drawer holds the names (the name can be edited; core's item update), BR attributes, allowed pools, the default sanction scale with a per-store table (sanction scale, enabled; stores are added from the organogram), the reorder grid (pool by default; store columns are shown when levels exist), the specification, and the item's papers (core attachments, owner `masterdata.item`). While a new name is typed the screen asks `GET /br/items/similar/`; a hit blocks Save until the user ticks that it is really new. Creating goes through `services_master.create_item`, which shares the clean-up approval's steps. Excel import opens core's import page (entity Item); it has no BR columns. Left for later: per-store reorder entry in the screen (stored by the API), editing the unit or item group of an existing item, a merge action from the warning.

## Built in 3.4: opening stock
`/br/opening` (Stock > Opening stock; `br.opening.enter` writes, `br.opening.approve` approves). Stepper Draft, In-Charge/AEN approval, Locked. Two tabs: the grid (one row per item and pool; New, S/H, U/S quantities and one unit rate per row; pool filter, search, progress) and Excel (template, upload with row errors, "check only"). `save_lines` checks the item is enabled for the store, the pool is allowed (core `ItemPool`), the grade exists, quantity >= 0 (feet-inches for `ft-in` units: `712'-6"`, `712-6`, `712.5`), unit rate >= 0 and required only when `br.opening.rate_required` is on; a wrong row saves nothing. Submit needs at least one line and a chain; approval runs through core's engine (D-BR-025): each approver acts once, the last yes posts one core opening document and locks the session; a send-back returns the draft with the reason. After the lock every change is 409 `session_locked`.
After the lock nothing in it changes; a mistake found later is corrected by a physical count (13.7, `test_other_store_work.py`). A locked opening stock is one of the conditions to go live.

Events: `br.opening.submitted` (to the approvers of the first step), `br.opening.locked`. Audit: started, lines saved, submitted, sent back, locked.
Not built: papers on the session or on each line (TODO), an approver's own read-only line view beyond the same grid, per-store override of the In-Charge switch (4.1).

## Open points
- The difference between 612 (pilot) and 526 (list) items will be resolved with BR during clean-up.
