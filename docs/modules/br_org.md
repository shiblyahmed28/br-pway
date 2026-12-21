# Module: Organisation, roles and mini HRM

Backend app: `backend/apps/br_org/` · Frontend: `frontend/src/features/br-org/` · Built in: Phase 1 · Status: see TODO.md

## Purpose
Holds BR's office hierarchy (HQ → Zone/CE → Division/DEN → Sub-division AEN/SAEN → SSAE/WAY), mirrored into core org units and warehouses. Creates the roles of each office (`SSAE-CML`, `SK-CML`, `AEN-CML`…), computes each role's office scope, and keeps a mini HRM: employees, designations, sections and gangs. It also provides the organogram screen.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.org.view` | see the organogram and office cards (everyone) |
| `br.org.manage` | add, edit, move or deactivate offices (Admin) |
| `br.roles.manage` | create/edit office roles, scope, permissions; assign users (Admin) |
| `br.hrm.manage` | employees, designations, sections, gangs, create logins (Admin; SSAE for own gangs if granted) |

## Entities
OfficeLevel, Office, OfficeRoleTemplate, BrRoleProfile, Designation, Employee, Section, Gang (see DATABASE.md §br_org). Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
stateDiagram-v2
  [*] --> PROPOSED
  [*] --> ACTIVE
  PROPOSED --> ACTIVE
  ACTIVE --> PILOTED
  PILOTED --> ACTIVE
  ACTIVE --> INACTIVE: only when no stock and no open documents
  INACTIVE --> ACTIVE
```

## Business rules
1. `create_office()` creates the core org unit (and a warehouse for store levels), then creates roles from the level's role templates (`services.create_office`).
2. Office `key` = level prefix + display code, and it is unique. Role name = `{post}-{display_code}` (D-BR-004).
3. Default scope: `SELF` for store roles and `SUBTREE` for monitoring roles. `auto_include` adds new offices under the subtree automatically. Extra or excluded offices are allowed (`services.refresh_role_scope`).
4. Moving an office (new parent) recomputes the scope of every role that is affected, in one transaction, and audits it.
5. An office can be deactivated only if it has zero stock and no open documents (`services.deactivate_office`).
6. One office can hold several posts, e.g. AEN and SAEN in one sub-division office. Who approves is a store setting (see br_store).
7. Creating a login for an employee sends a one-time set-password link through the OTP service (email or SMS per settings). The link is valid for 24 hours.
8. Every employee belongs to one office. Gang members also have a gang. Mobile numbers are unique and normalised to +8801XXXXXXXXX.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Organogram (bands, zoom/pan, zone filter, export) | /br/org | theme.html#org | /br/offices/tree/ |
| Office drawer (info, roles, users, edit) | /br/org (drawer) | theme.html#org → click | /br/offices/{key}/, /roles/ |
| Office form | drawer | theme.html#org → New office | POST /br/offices/ |
| Users & roles (list, form, role editor: dashboard, scope tree, permissions) | /br/users | theme.html#users | /br/employees/, /br/users/, roles API |
| Sections & gangs | /br/gangs | (table style as #users) | /br/sections/, /br/gangs/ |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.office.display_template` | `SSAE/WAY {name}` | display name pattern per level |
| `br.role.name_pattern` | `{post}-{code}` | role naming |
| `br.ui.default_theme` | `br-gov` | default theme of the organisation (added by 0.3) |

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.office.created` | admin copy |
| `br.user.created` | new user (set-password link) |
| `br.role.assigned` | user + admin |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| HRM sync (later) | `EmployeeSource` | manual/CSV | Smart HRM API |

## Open points
- Office coordinates are to be confirmed by BR (Q6).
- Gang membership comes from the Daily Note counts. Real names are entered by the SSAE.

## Shell configuration endpoint (built in 0.2)
`GET /api/v1/br/config/` (any signed-in user; core requires every `/api/v1` route to be authenticated) returns `{demo_mode, default_lang, logo_url}` from env (`BR_DEMO_MODE`, `BR_DEFAULT_LANG`) and `settings.BR_LOGO_URL`. It holds no office data. Selector: `br_org.selectors.get_public_config()`. Used by `BrShell` and `DemoBar`.

## `br_setup` (built in 0.3)
`python manage.py br_setup [--dry-run]` applies BR's defaults on top of Smart Inventory and is safe to run again: the **Bangladesh Railway** organisation (`BR`; Bangla default language, Asia/Dhaka, BDT, brand green), terminology overrides (SSAE/WAY, চাহিদাপত্র, স্টক ক্যাটাগরি, অবস্থা (ধরণ), আইটেম গ্রুপ), SI module flags switched off for BR (`procurement`, `outbound`, `custody`, `rfid`, `ble`, `ai`), `br.ui.default_theme`, and the permission registry sync. Data: `br_profile.py`. A value an admin changed is never overwritten: it is printed as `CONFLICT`. All settings and permissions of the module docs are listed in `settings_index.py` and tested. Not overridden because SI has no such label: Store keeper and Delivery challan (they come with BR's own i18n files).

## Demo seed framework (built in 0.4)
`python manage.py seed_br_demo [--only NAME] [--reset]` runs `br_setup`, then every step registered with `@br_seed(order=NN, name="...")` in an app's `seeds.py` (`apps/br_org/seeding.py`), each step in its own transaction, and prints "created / already there" per step. A step must be idempotent and create rows through `ctx.get_or_create(Model, defaults=..., **lookup)` (or call `ctx.record(obj)` for rows a service created); that is what records them in `br_org_seedrecord`. `--reset` deletes only recorded rows, newest first, keeps (and counts as "kept") a row something else still points at, and **refuses when `BR_DEMO_MODE` is false**. `--reset --only NAME` resets one step. `br_setup` data (organization, terminology, flags) is not demo data and stays.
Step order guide: 10 identity and offices, 20 roles and users, 30 masters and items, 40 stock, 50 documents, 60 reports and map.

## Offices (built in 1.1)
Models `OfficeLevel` (5 seeded levels, step `levels`) and `Office` (a profile of a core org unit, plus a core warehouse for the store level). All writes go through `services.py`, which calls **core services** for the org unit and warehouse: `create_office(level, parent, display_code, name_bn, name_en, status, station_code, lat, lon, den_number, actor)`, `update_office(office, **changes)` (names, contact, position, order, status; mirrored to the org unit and warehouse), `move_office(office, new_parent)` (re-parents the org unit too; refuses cycles and wrong levels), `deactivate_office` (refused with active sub-offices, with stock in the store (core's answer), or with a draft document or open transfer; closes the unit and the warehouse) and `reactivate_office`. Reads in `selectors.py`: `office_tree(organization_id)` (one query), `descendants`, `is_descendant`, `office_by_key`, `has_open_documents`. Key rules: D-BR-004 and D-BR-016. Scope filtering comes with 1.3; until then the selectors take an organization id and the API does not exist yet.

## Organogram seed and import (built in 1.2)
Seed step `organogram` (order 20) and `python manage.py import_offices --file x.json [--dry-run]` share one loader, `services.import_organogram(data)`, which reads the v7 format (`hq`, `zones[].dens[].subs[].ssae[]`) and uses `create_office`, so each SSAE/WAY gets its warehouse. The seed reads the packaged copy `backend/apps/br_org/data/organogram-v7.json` (a test keeps it equal to `docs/data/`). Mapping: `CE-E` to zone code `E`, `DEN1-DA` to a DEN with number 1 and code `DA`, `DEN-LMH` to a DEN without a number (key `DEN-LMH`), SSAE status `E`/`P`/`L` to ACTIVE/PROPOSED/PILOTED, a `proposed` flag on DEN or sub-division to PROPOSED. A key that would appear twice stops the load before anything is written (`OrganogramError`). Re-running updates names, status and station, and moves an office whose parent changed. `aen_code_override` is only a note in the parsed spec; it is not stored.
