# Module: Warehouses and locations

Backend app: `backend/apps/warehouses/` · Frontend: `frontend/src/features/warehouses/` · Built in: 4.1–4.3 · Status: backend of warehouses, locations and levels **built in 4.1** (D-050); team and policies 4.2; screens 4.3. See TODO.md

## Purpose
Warehouses (stores, depots, sites) with a configurable location tree, capacity and status; the warehouse team derived from role assignments; item-warehouse policies (allowed, min/max, reorder point, lead time, default location).

## Users and permissions
| Role / permission | Can |
|---|---|
| `warehouses.warehouse.view` (4.1) | read warehouses, their location tree, locations and level names |
| `warehouses.warehouse.create` / `.edit` (4.1) | create a warehouse / change, deactivate and reactivate it, move it to another unit |
| `warehouses.location.manage` (4.1) | create, change, move, deactivate locations, make them in bulk, rename the levels |
| `warehouses.policy.manage` (4.2) | item-warehouse policies and type rules |

Scope (4.1): a warehouse is reached through its organization unit (an ORG_UNIT scope contains it, subtree included); a location through its warehouse. A warehouse with no unit is reached by organization-wide roles only. Roles with a WAREHOUSES scope hold the permission but reach nothing until 4.2 (`FUTURE(4.2)`). Creating or editing a warehouse needs the permission for the unit it is put in; the levels of the whole organization need an organization-wide role.

## Entities
Warehouse (type CENTRAL/REGIONAL/DEPOT/WARD/SITE/VIRTUAL_TRANSIT/QUARANTINE, status, org unit, address, geo), LocationLevel (org-defined names and depth), Location (tree, full code e.g. A-03-R2-S4, capacity qty/weight/volume, pickable/receivable, status ACTIVE/INACTIVE/MAINTENANCE/BLOCKED), ItemWarehousePolicy, ItemTypeWarehouseRule. System locations per warehouse: RECEIVING, DISPATCH, IN_TRANSIT (virtual), QUARANTINE.
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. INACTIVE/BLOCKED locations accept no posting; MAINTENANCE blocks receipts only (setting `warehouses.maintenance_receipts`, off by default; issues out of a location under maintenance are always allowed). The worst status of the location, its ancestors and its warehouse counts: a blocked rack blocks every shelf under it. `selectors.can_post_to(location, "IN"|"OUT")` answers, `ensure_can_post_to` raises 422 `location_not_postable` (the posting service, 5.2, calls it for every line). `is_pickable` and `is_receivable` are hints for picking and putaway, not posting rules.
2. Capacity is soft (warn) by default, hard per warehouse setting `inventory.capacity_check`. Quantity capacity is in the location's unit of measure, weight in kg, volume in m³; a dimension with no capacity is not checked. `selectors.capacity_check` / `ensure_capacity` compare `current + adding` (the caller supplies both, in the capacity unit); exactly full fits.
3. The team page reads role assignments — warehouses have no in-charge fields.
4. A warehouse added to an org unit is automatically in the scope of ORG_UNIT assignments on that unit.
5. **Location codes.** A location has one `code` (a segment: capital letters, digits, `.` `_`, up to 20, no `-`) and a `full_code` that joins the segments from the top (`A-03-R2-S4`). The full code is unique in the warehouse; a segment may repeat under different parents. The code never changes (it is on labels); the location can be moved.
6. **Levels.** Depth 1 is the top. The organization has a default set (Zone, Aisle, Rack, Shelf, Bin), renameable in English and Bangla and extendable to 10; one warehouse may have its own set instead. A location cannot be deeper than the levels; a level in use cannot be dropped.
7. **System locations.** Every warehouse has RECEIVING, DISPATCH, IN_TRANSIT (virtual) and QUARANTINE, made with it. They cannot be moved, deactivated or hold sub-locations; their names and capacity can be edited.
8. **Moving** a location takes its whole subtree along; it is refused under itself or a descendant (cycle), into another warehouse, under an inactive or system location, beyond the deepest level, or onto an existing full code. Structure changes in one warehouse run one at a time (a row lock).
9. **Deactivation.** A location with active sub-locations cannot be deactivated; a location cannot be reactivated under an inactive parent or in an inactive warehouse; nothing is added to an inactive warehouse. Rows are never deleted. `FUTURE(5.1)`: also refuse while stock is on hand.
10. **Bulk creation.** `levels` has one entry per depth; each code is made under every location of the entry above (Rack R1–R10 then Shelf S1–S5 under a zone is 10 racks and 50 shelves). All or nothing, at most 2000 rows, one audit entry for the call; `preview` returns the codes only; `skip_existing` leaves existing codes alone and builds below them.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Warehouses list / detail (Locations, Team, Policies tabs) | /warehouses | theme.html#warehouse | `/warehouses/`, `/locations/`, `/warehouses/{id}/team/`, `/item-warehouse-policies/` |
| Bulk location creation | /warehouses/:id/locations/bulk | theme.html#warehouse | `/locations/bulk/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## As built (4.1)
Backend only. `backend/apps/warehouses/`: `models.py` (`Warehouse`, `LocationLevel`, `Location`), `services.py` (create/update/status of warehouses and locations, `move_location`, `bulk_create_locations`, `set_levels`, `ensure_system_locations`, `ensure_default_levels`), `selectors.py` (lists, `location_tree`, `level_rows`, `can_post_to`, `ensure_can_post_to`, `capacity_check`, `ensure_capacity`), `api/`. Setting definitions: `inventory.capacity_check` (SOFT / HARD) and `warehouses.maintenance_receipts` (both settable at organization and warehouse level). Audit actions: `warehouses.warehouse.created / updated / status_changed / deactivated / reactivated`, `warehouses.location.created / updated / moved / status_changed / deactivated / reactivated / bulk_created`, `warehouses.levels.changed`. No events are published yet. No demo warehouses until 4.2 (the seeder builds WH-A, WH-B, WH-C with location trees there).

## Open points
- Custom fields on warehouses (`FUTURE(4.3)`, with the form); location barcode (`FUTURE(7.1)`); "no stock on hand" checks before a deactivation (`FUTURE(5.1)`); the occupancy shown next to capacity needs the balances (`FUTURE(5.5)`).
