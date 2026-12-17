# Module: Warehouses and locations

Backend app: `backend/apps/warehouses/` · Frontend: `frontend/src/features/warehouses/` · Built in: 4.1–4.3 · Status: see TODO.md

## Purpose
Warehouses (stores, depots, sites) with a configurable location tree, capacity and status; the warehouse team derived from role assignments; item-warehouse policies (allowed, min/max, reorder point, lead time, default location).

## Users and permissions
| Role / permission | Can |
|---|---|
| `warehouses.warehouse.view/create/edit` | warehouses |
| `warehouses.location.manage` | location tree |
| `warehouses.policy.manage` | item-warehouse policies and type rules |

## Entities
Warehouse (type CENTRAL/REGIONAL/DEPOT/WARD/SITE/VIRTUAL_TRANSIT/QUARANTINE, status, org unit, address, geo), LocationLevel (org-defined names and depth), Location (tree, full code e.g. A-03-R2-S4, capacity qty/weight/volume, pickable/receivable, status ACTIVE/INACTIVE/MAINTENANCE/BLOCKED), ItemWarehousePolicy, ItemTypeWarehouseRule. System locations per warehouse: RECEIVING, DISPATCH, IN_TRANSIT (virtual), QUARANTINE.
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. INACTIVE/BLOCKED locations accept no posting; MAINTENANCE blocks receipts only (setting).
2. Capacity is soft (warn) by default, hard per warehouse setting.
3. The team page reads role assignments — warehouses have no in-charge fields.
4. A warehouse added to an org unit is automatically in the scope of ORG_UNIT assignments on that unit.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Warehouses list / detail (Locations, Team, Policies tabs) | /warehouses | theme.html#warehouse | `/warehouses/`, `/locations/`, `/warehouses/{id}/team/`, `/item-warehouse-policies/` |
| Bulk location creation | /warehouses/:id/locations/bulk | theme.html#warehouse | `/locations/bulk/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## Open points
- none
