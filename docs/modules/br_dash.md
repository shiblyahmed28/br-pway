# Module: Dashboards

Backend app: `backend/apps/br_dash/` · Frontend: `frontend/src/features/br-dash/` · Built in: Phase 7 · Status: see TODO.md

## Purpose
Provides the scope-aware KPI services and the eight dashboards: HQ, DEN, AEN/SAEN monitoring, SSAE In-Charge, Store Keeper and Admin. Every dashboard has pending-tasks and out-of-stock/reorder widgets. Monitoring users can narrow the SSAE/WAY offices they see.

## Users and permissions
| Permission / role | Can |
|---|---|
| dashboard type of the role | HQ, DEN, SUBDIV, INCHARGE, KEEPER, ADMIN (a type that is not one of the caller's is 404) |

## Entities
No new tables except `br_dash_dailysnapshot` (office, day, value, items, below_reorder, out_of_stock, receipts_qty, issues_qty, has_state) filled nightly to keep trends fast. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
flowchart LR
  L[core ledger + balances] --> S[nightly snapshot job]
  L --> Q[live KPI selectors]
  S --> T[trend endpoints]
  Q --> D[dashboard API by type, ?offices= filtered to scope]
```

## Business rules
1. `?offices=` is intersected with the caller's scope and is never widened.
2. KPIs: stock value (Σ qty × weighted average rate; S/H and U/S at the rate factors `br.value.grade_factor`), item lines, below reorder, out of stock, pending approvals (for me), transfers in transit, returns submitted x/y, receipts vs issues (12 months), value by pool, most used (12 months by issue qty), dead stock (no issue or transfer out in `br.dead_stock.months`, D-BR-075).
2a. Stock values use the grade's own `value_factor` (as `stock_view` and the stock reports do), so a tile equals its report's total. Since D-BR-048 (16) the master setting `br.value.grade_factor` rules (the grade's `value_factor` is the fallback), in the tiles, the stock view and the stock reports alike; this supersedes D-BR-044 point 2.
3. The HQ dashboard adds value by zone and DEN and return status by DEN. The Admin dashboard shows offices, users, roles, items, failed logins, deliveries and the audit log tail.
4. Every number links to the report that explains it.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Dashboards (6 role variants; `/` redirects here) | /br/dashboard | theme.html#dash with the Demo bar | /br/dashboard/{type}/ |

## Jobs and commands
| Name | When | What |
|---|---|---|
| `br_dash.snapshot_nightly` | beat, 01:00 Dhaka | yesterday's `DailySnapshot` for every store with a warehouse, and the movements of any of the last 7 days a missed run left out; one store failing is logged and skipped; safe to run twice |
| `python manage.py br_dash_backfill [--months 12] [--rebuild]` | by hand, once on a new or upgraded database | snapshots for the past months (receipts and issues every day, the full state at month ends and yesterday). `--rebuild` redoes existing days but never replaces a real stored state |

- Demo story (10.1, D-BR-099): `demo_story.py` plans and tells the history of every store through the services; `seeds.py` runs it as step `history`, several stores at once (`BR_SEED_WORKERS`). `make seed-br-reset` clears the demo's business records first (`br_org/seeding_clear.py`). Demo mode only.

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.dead_stock.months` | 12 |  |
| `br.value.grade_factor` | `{"NEW":1,"SH":0.6,"US":0.2}` | valuation display |

## Open points
- CO-223 (goods sent back from the road count as a receipt), CO-239 (critical items and KPI targets), CO-247 (wrong office words for a CE). The dashboards of the SSAE and keeper are rebuilt in 15.3, AEN/SAEN and DEN in 15.8, DG, ADG and CE in phase 17.
