# Module: Master data

Backend app: `backend/apps/masterdata/` · Frontend: `frontend/src/features/masterdata/` · Built in: 3.1–3.4 · Status: see TODO.md

## Purpose
Item master and everything it needs: units of measure and conversions, category tree, item types, brands, manufacturers, items/SKUs with typed custom fields, suppliers, and parties (receivers and customers).

## Users and permissions
| Role / permission | Can |
|---|---|
| `masterdata.item.view/create/edit` | items |
| `masterdata.category.manage`, `masterdata.uom.manage` | categories, types, UOMs |
| `masterdata.customfield.manage` | custom field definitions |
| `masterdata.supplier.view/manage`, `masterdata.party.manage` | suppliers and parties |

## Entities
UOM (class, symbol, decimals allowed), UOMConversion (generic or item-specific, factor NUMERIC(24,12)), Category (tree), ItemType (default tracking, UOM, returnable, custom field set), Brand, Manufacturer, Item (SKU, names bn/en, category, type, base/purchase/issue UOM, tracking BULK/LOT/SERIALIZED, returnable, shelf life, legacy code, has_movements), CustomFieldDefinition/Value, Supplier, Party (USER, EMPLOYEE, DEPARTMENT, OFFICE, EXTERNAL_PERSON, CONTRACTOR, ORGANIZATION, CUSTOMER, OTHER).
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. Setup order is guided: UOM → categories → item types → items (setup checklist).
2. Conversions use Decimal; base quantities round HALF_UP at 6 dp; cross-class conversions only item-specific.
3. Tracking mode and base UOM are locked once the item has movements (service check + DB trigger).
4. Masters in use are deactivated, never deleted; deactivated masters cannot be used on new documents.
5. Search uses pg_trgm on name_en, name_bn, SKU and legacy code (Bangla fragments work).

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| UOMs & conversions | /masterdata/uoms | list pattern | `/uoms/`, `/uom-conversions/` |
| Categories (tree) | /masterdata/categories | theme.html#warehouse tree | `/categories/` |
| Item types, brands, manufacturers | /masterdata/… | list pattern | `/item-types/` … |
| Items list / detail / form | /masterdata/items | theme.html#item | `/items/`, `/custom-fields/` |
| Suppliers, parties | /masterdata/suppliers, /parties | list pattern | `/suppliers/`, `/parties/` |

## As built (3.1)
Backend `apps/masterdata/`: `models.py`, `services.py` (all writes, audited; `convert()`), `selectors.py`, `api/` (one generic `MasterViewSet`), `permissions.py`, `settings_defs.py`, `seed.py`, `tests/`.
- **Who:** reading everything below needs `masterdata.item.view`; units and conversions need `masterdata.uom.manage`; categories, item types, brands and manufacturers need `masterdata.category.manage`. Changing them needs the permission organization-wide (master data is shared by the whole organization).
- **Codes** are capital letters, digits, `.`, `_`, `-` (up to 40), unique per organization, and never change. A UOM's class never changes either.
- **`convert(qty, from_uom, to_uom, item=None)`** returns a `Decimal` rounded half up at 6 places. It uses the item's own rule first, then the generic rule, in both directions (dividing by the factor, so BOX(12) to PCS and back is exact). Different classes convert only through an item's rule (the item column is a plain id until 3.2); otherwise 400 `no_conversion`. Rules do not chain. Whether a result may have decimals (`decimals_allowed`) is enforced where quantities are posted (5.2), not here.
- **Categories** are a tree with a materialized `path` (`/<id>/<id>/`). Depth limit: setting `masterdata.category_max_depth` (default 6). Moving a category under itself or a descendant is 400 `cycle`; the whole subtree's paths are rewritten in one transaction. A category with active sub-categories cannot be deactivated; a sub-category cannot be reactivated under a deactivated parent.
- **Deactivated** units, categories and similar cannot be chosen for new records (400 `inactive`), but a record that already uses one keeps working: an item type is only checked when its unit or category is being set to something new.
- **Item types** carry a default tracking mode, unit, category and "returnable" flag (the category default was added in 3.1, D-044). `FUTURE(7.3)` identification policy and `FUTURE(3.2)` custom field set attach here.
- **Demo data** (`seed_demo`, both demo organizations): 13 units with bn names, six conversions (BOX, DOZEN, PAIR to PCS; KG to G; L to ML; M to CM), categories Stationery > Paper, ICT Equipment, Electrical, item types Consumable, Asset, Spare part.

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## Open points
- none
