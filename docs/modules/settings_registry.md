# Module: Master Settings, module flags, terminology, numbering

Backend app: `backend/core/settings_registry/` · Frontend: `frontend/src/features/settings_registry/` · Built in: 2.2 (numbering admin UI 13.3) · Status: see TODO.md

## Purpose
Everything a client can change without code. Each app registers setting definitions; values resolve Item → Warehouse → Organization → System → default. Also module flags, terminology overrides (bn/en labels) and number series.

## Users and permissions
| Role / permission | Can |
|---|---|
| `settings.view` | see effective settings |
| `settings.manage` | change settings at allowed levels |
| Super Admin | system level |

## Entities
SettingDefinition (key `module.name`, type, default, allowed levels, secret flag, validation, bn/en label/help), SettingValue (level, org/warehouse/item, value; secrets encrypted), FeatureFlag (module flags), TerminologyOverride (key → text_en/text_bn), NumberSeries (org, doc type, fiscal year, prefix, pattern `{PREFIX}-{FY}-{SEQ:6}`, next value).
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. Business behaviour reads settings only through `settings_registry.get()`; never from Django settings.
2. Secret values are encrypted and never returned by the API (shown as `********` / `has_value: true`).
3. Every change is audited and bumps the cache version.
4. Number allocation locks the series row inside the posting transaction: gap-free for posted documents.
5. Module flags hide menus and make the module's endpoints return 404 when off.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Master Settings (generated, grouped by module, shows source level) | /admin/settings | theme.html#settings | `/settings/` |
| Modules | /admin/settings/modules | theme.html#settings | `/feature-flags/` |
| Terminology | /admin/settings/terminology | theme.html#settings | `/terminology/` |
| Numbering | /admin/settings/numbering | theme.html#settings | `/number-series/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| — | | | |

## Customization mechanisms (configuration only — D-009)
| Mechanism | Changes | Built in |
|---|---|---|
| Settings registry | behaviour switches/values per level | 2.2 |
| Module flags | procurement, outbound, custody, gate_pass, condemnation, rfid, ble, ai, sms on/off | 2.2 |
| Custom fields | extra typed fields on items, types, suppliers, warehouses, lots, units | 3.2 |
| Terminology | any UI label in en/bn (e.g. Warehouse → "Store"/"ভান্ডার") | 2.2 |
| Number series | prefix/pattern/reset per document type | 2.2 / 13.3 |
| Approval chains | steps, modes, approvers, conditions | 9.1 |
| Entitlements | who may request how much per period | 9.3 |
| Print & label templates | PDF layouts per document and language | 7.1 / 13.3 |
| Notification rules | event → recipients → channels → template | 2.3 |
| Report access & dashboard defaults | per role | 8.1 / 8.3 |
| Location levels, statuses, reason codes | warehouse tree names, extra inventory statuses, adjustment reasons | 4.1 / 5.1 |
| Industry profiles | versioned bundle of all of the above | 13.4 |

If a client need cannot be met by these, add a **generic** setting or feature (D-entry + sub-phase) — never client-specific code.

## Setting definitions (agents add rows as they register settings)
| Key | Type | Default | Levels | Sub-phase |
|---|---|---|---|---|
| `inventory.allow_negative_stock` | bool | false | org, warehouse | 5.2 |
| `inventory.capacity_check` | choice soft/hard | soft | org, warehouse | 4.1 |
| `workflow.allow_self_approval` | bool | false | org | 9.1 |
| `workflow.reservation_expiry_days` | int | 7 | org, warehouse | 9.4 |
| `notifications.admin_bcc` | email | from `ADMIN_NOTIFICATION_EMAIL` | system, org | 2.3 |

## Open points
- none
