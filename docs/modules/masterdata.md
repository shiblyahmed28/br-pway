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

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## Open points
- none
