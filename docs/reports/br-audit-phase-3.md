# BR audit: phase 3 (Items and opening stock)

BR's own file name (`docs/reports/audit-phase-3.md` is Smart Inventory's). Date: 2026-12-22.
Method: one read-only `subphase-auditor` per prompt (3.1 to 3.4), phase-wide checks, then fixes with a test that fails first.

## Verdict: CLEAN after fixes (open items are in TODO.md "Left TBD (audit 3)")

## 3.1 Item attributes: BUGS, fixed
| Item | Status | Fix |
|---|---|---|
| Models, seeds, units, reorder, events, API, tests, docs (27 checks) | DONE | `test_items.py`, `test_api.py`: 25 passed |
| Pool colours differed from the mockup tokens | FIXED | `POOLS` now uses `#0F766E #7C3AED #D97706 #2563EB #DC2626`; test asserts them (failed before) |
| Bangla pool names differed from the mockup ("ইমপ্রেস স্টক" ...) | FIXED | seeds, i18n and tests aligned |
| API.md summary row had a wrong path | FIXED | `/br/items/{id}/reorder-levels/` GET, PUT |

## 3.2 Clean-up and import: GAPS, fixed or recorded
| Item | Status | Fix |
|---|---|---|
| Normaliser, mapping, models, command, review screen, approval (25 checks) | DONE | 84 backend + 7 frontend tests |
| Review screen had no item-group column | FIXED | `group_code` is editable (service, serializer, screen); tests `test_the_item_group_of_a_group_can_be_changed_to_a_known_one_only`, `lets the item group be changed` |
| Seed imports an unapproved fixture | DEVIATION-RECORDED | D-BR-024 (5); owner decision in TODO |
| Stale sentence in `br_items.md` | FIXED | |

## 3.3 Item master screen: GAPS, fixed or recorded
| Item | Status | Fix |
|---|---|---|
| List, drawer, similar-name warning, overrides, menu | DONE | 15 vitest, 6 backend tests |
| Per-store reorder levels were read-only | FIXED | editable cell + "add a store" in the drawer; test `sets a reorder level for one store` |
| `?page=abc` gave a 500 | FIXED | `_number()` gives a 400; test `test_a_bad_paging_number_is_a_400_not_a_500` (also covers the opening grid) |
| Duplicate-name test accepted any 400 | FIXED | now checks `similar_item` |
| Barcode, last rate, mockup KPIs | DEVIATION-RECORDED | D-BR-026 |
| Screenshot | DEFERRED (no browser) | TODO |

## 3.4 Opening stock: GAPS, fixed or deferred
| Item | Status | Fix |
|---|---|---|
| Models, resolvers, approval, posting, lock, Excel, UI, authz (29 checks) | DONE | 21 backend + 10 frontend tests |
| No papers/attachments | PARTIAL, FIXED at session level | owner type `br_items.openingsession` registered; page shows the papers list; test added. Per-row attach stays in TODO |
| Always-true resolver assert | FIXED | |
| Per-office In-Charge override | DEFERRED to 4.1 | |
| Screenshot, Cumilla demo data | DEFERRED (phase 4 stock page, phase 10 seed) | TODO |

## Phase-wide checks
- Authz matrix covers all new routes (967 passed); i18n parity OK; no `print` or secrets in BR code; `make migrate-check` OK (scratch DB from zero).
- No core file changed (`git diff --stat upstream/master -- backend/core` empty); UPSTREAM-003 records the one core test deselected.
