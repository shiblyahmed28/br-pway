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
| `br.acting.manage` | name and end acting persons for the posts one level down (CE, ACE, DEN, AEN, SAEN; the Admin for every post) |
| `br.hrm.manage` | employees, designations, sections, gangs, create logins and reset them, import employees (Admin) |
| `br.hrm.manage_own` | employees, sections and gangs of the offices in the holder's own scope, no logins and no designations (SSAE, if the admin grants it) |

## Entities
OfficeLevel, Office, OfficeRoleTemplate, BrRoleProfile, Designation, Employee, Section, Gang, ActingAssignment (see DATABASE.md §br_org). Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
stateDiagram-v2
  [*] --> PROPOSED
  [*] --> PREPARING
  PROPOSED --> PREPARING
  PREPARING --> LIVE: every check says yes, the Admin turns it live
  LIVE --> CLOSED: no stock and no open documents
  PREPARING --> CLOSED
  CLOSED --> PREPARING: opened again
```
Only a store passes through PREPARING; any other office is PROPOSED, LIVE or CLOSED.

## Business rules
1. `create_office()` creates the core org unit (and a warehouse for store levels), then creates roles from the level's role templates (`services.create_office`).
2. Office `key` = level prefix + display code, and it is unique. Role name = `{post}-{display_code}` (D-BR-004).
3. Default scope: `SELF` for store roles and `SUBTREE` for monitoring roles. `auto_include` adds new offices under the subtree automatically. Extra or excluded offices are allowed (`services.refresh_role_scope`). The rule is written into the **core role's default scope**; core computes what every holder reaches (D-BR-017).
4. Moving an office (new parent) recomputes the scope of every role that is affected, in one transaction, and audits it.
5. An office can be deactivated only if it has zero stock and no open documents (`services.deactivate_office`).
6. One office can hold several posts, e.g. AEN and SAEN in one sub-division office. Who approves is a store setting (see br_store).
7. **Shown name** (`naming.py`): the Admin types the place, the server writes `SSAE/WAY-<place>` by `br.store.name_format` into office, org unit, warehouse and role names. A change of the setting renames every store. No other code builds the name; two tests watch it (`test_naming.py`, `storeName.test.ts`).
8. **Who holds a post** (`holders.holders(office, post, at)`): the acting person in place of the holder, else the holder; the SSAE for SK in a store without a keeper. Approvals, messages, transfers, returns, papers and the map ask here.
9. **Acting person** (`services_acting.py`): named by the Admin or the officer one level up, for whole days, never two for one post on one day. The rights are a core role assignment for these days. Open approvals move when it begins and ends (at once, and by the job `br_org.follow_acting` at 00:01). The absent person still logs in but cannot answer approvals of that post. Papers show "ভারপ্রাপ্ত" and both names.
10. **Going live** (`golive.py`): a store that is not LIVE refuses every movement (`store_not_live`); a PREPARING store takes only its opening stock. Checks are registered with `register_check`: an SSAE with a valid number, the memo number (14.1), opening stock approved. An import of the organogram never changes a state.
11. Creating a login for an employee sends a message (SMS or e-mail) that names the page of the first login. It holds no secret, so it does not expire. A login needs a mobile number.
12. Every employee belongs to one office. Gang members also have a gang. Mobile numbers are unique and stored as `01XXXXXXXXX`.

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
| `br.approval.in_against_pr` | true | does this source of stock in need approval |
| `br.approval.in_project` | true | does this source of stock in need approval |
| `br.approval.in_contract` | true | does this source of stock in need approval |
| `br.approval.in_section_rehab` | true | does this source of stock in need approval |
| `br.approval.in_recovered` | true | does this source of stock in need approval |
| `br.approval.direct_in` | true | does this source of stock in need approval |
| `br.approval.direct_out` | `above_limit` | when does direct stock out need the AEN/SAEN: never / above_limit / always (used since 13.3) |
| `br.approval.den_large_excess` | false | the DEN too when far above a limit (used since 13.2) |
| `br.approval.large_excess_times` | 3 | above how many times the limit that is (used since 13.2) |
| `br.approval.reminder_days` | 1 | days before the approver is reminded |
| `br.approval.den_after_days` | 3 | days before the DEN is told |
| `br.sanction.new` | 65 | the sanction scale printed on the B.R.E/1730 for new items, for all stores or one (used since 14.3) |
| `br.sanction.sh` | 60 | the sanction scale printed on the B.R.E/1730 for S/H items, for all stores or one (used since 14.3) |
| `br.sanction.us` | 50 | the sanction scale printed on the B.R.E/1730 for U/S items, for all stores or one (used since 14.3) |
| `br.login.phone_days` | 30 | days a known phone needs no new code |
| `br.login.web_otp` | `every_login` | when the website asks for the code; the Admin always needs it |
| `br.login.browser_days` | 30 | days a known browser needs no new code |
| `br.login.codes_per_number` | 5 | codes one mobile number may ask for in 10 minutes |
| `br.login.tries_per_address` | 200 | logins from one network address in 10 minutes |
| `br.entry.late_reason_days` | 3 | an older paper date needs a reason |
| `br.return.recipients` | all four levels | who receives the monthly return (read by br_reports, 14.4) |
| `br.store.name_format` | `SSAE/WAY-{name}` | how a store is written in both languages; every store is renamed when it changes |
| `br.challan.qr` | true | QR code on the challan (used from 14.2) |
| `br.app.oldest_version` | empty | oldest app version that still works (used from 18.8) |
| `br.summary.enabled` | true | the monthly summary by e-mail (used from 17.4) |
| `br.summary.day` | 5 | the monthly summary by e-mail (used from 17.4) |

How settings work, who changes them and the API: `docs/modules/settings.md`.

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.office.created` | admin copy |
| `br.user.created` | new user (page of the first login) |
| `br.role.assigned` | user + admin |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| HRM sync (later) | `EmployeeSource` | manual/CSV | Smart HRM API |

## Open points
- Office coordinates are to be confirmed by BR (Q6).
- Gang membership comes from the Daily Note counts. Real names are entered by the SSAE.

## Shell configuration endpoint (built in 0.2)
`GET /api/v1/br/config/` (any signed-in user; core requires every `/api/v1` route to be authenticated) returns `{demo_mode, default_lang, logo_url, debug}` from env (`BR_DEMO_MODE`, `BR_DEFAULT_LANG`), `settings.BR_LOGO_URL` and `settings.DEBUG` (opens `/dev/ui`). It holds no office data. Selector: `br_org.selectors.get_public_config()`. Used by `BrShell` and `DemoBar`.

## `br_setup` (built in 0.3)
`python manage.py br_setup [--dry-run]` applies BR's defaults and is safe to run again: the **Bangladesh Railway** organisation (`BR`; Bangla default language, Asia/Dhaka, BDT, brand blue `#0F3B5C`), one terminology override (SSAE/WAY on the numbering page; BR's own pages carry their words themselves), module flags of the base switched off for BR (`procurement`, `outbound`, `custody`, `rfid`, `ble`, `ai`), and the permission registry sync. Data: `br_profile.py`. A value an admin changed is never overwritten: it is printed as `CONFLICT`. All settings and permissions of the module docs are listed in `settings_index.py` and tested.

## Permissions added after the first seed
Seed step `later_template_codes` (order 31) gives a permission added later (today `br.items.view`, to the posts SK and SSAE) to the templates of those posts and to their existing roles, except roles the admin changed by hand. `role_templates` only creates what is missing, so without this step an old database would not get the new code. Test: `test_later_template_codes.py`.

## Demo seed framework (built in 0.4)
`python manage.py seed_br_demo [--only NAME] [--reset] [--fresh]` runs `br_setup`, then every step registered with `@br_seed(order=NN, name="...")` in an app's `seeds.py` (`apps/br_org/seeding.py`), each step in its own transaction, and prints "created / already there" per step. A step must be idempotent and create rows through `ctx.get_or_create(Model, defaults=..., **lookup)` (or call `ctx.record(obj)` for rows a service created); that is what records them in `br_org_seedrecord`. `--reset` deletes only recorded rows, newest first, keeps (and counts as "kept") a row something else still points at, and **refuses when `BR_DEMO_MODE` is false**. `--reset --only NAME` resets one step. `br_setup` data (organization, terminology, flags) is not demo data and stays.
Step order guide: 10 identity and offices, 20 roles and users, 30 masters and items, 40 stock, 50 documents, 60 reports and map.

## Offices (built in 1.1)
Models `OfficeLevel` (5 seeded levels, step `levels`) and `Office` (a profile of a core org unit, plus a core warehouse for the store level). All writes go through `services.py`, which calls **core services** for the org unit and warehouse: `create_office(level, parent, display_code, name_bn, name_en, status, station_code, lat, lon, den_number, actor)`, `update_office(office, **changes)` (names, contact, position, order, status; mirrored to the org unit and warehouse), `move_office(office, new_parent)` (re-parents the org unit too; refuses cycles and wrong levels), `deactivate_office` (refused with active sub-offices, with stock in the store (core's answer), or with a draft document or open transfer; closes the unit and the warehouse) and `reactivate_office`. Reads in `selectors.py`: `office_tree(organization_id)` (one query), `descendants`, `is_descendant`, `office_by_key`, `has_open_documents`. Key rules: D-BR-004 and D-BR-016. Scope filtering comes with 1.3; until then the selectors take an organization id and the API does not exist yet.

## Organogram seed and import (built in 1.2)
Seed step `organogram` (order 20) and `python manage.py import_offices --file x.json [--dry-run]` share one loader, `services.import_organogram(data)`, which reads the v7 format (`hq`, `zones[].dens[].subs[].ssae[]`) and uses `create_office`, so each SSAE/WAY gets its warehouse. The seed reads the packaged copy `backend/apps/br_org/data/organogram-v7.json` (a test keeps it equal to `docs/data/`). Mapping: `CE-E` to zone code `E`, `DEN1-DA` to a DEN with number 1 and code `DA`, `DEN-LMH` to a DEN without a number (key `DEN-LMH`), SSAE status `E`/`L` to PREPARING and `P` to PROPOSED (the demo seed step `live_stores` then turns the preparing stores live, in demo mode only), a `proposed` flag on DEN or sub-division to PROPOSED. A key that would appear twice stops the load before anything is written (`OrganogramError`). Re-running updates names and station, never a state, and moves an office whose parent changed. `aen_code_override` is only a note in the parsed spec; it is not stored.

## Office roles and scope (built in 1.3)
**Templates** (`OfficeRoleTemplate`, seeded by step `role_templates`): HQ: DG, ADG-INFRA; Zone: CE, ACE; Division: DEN; Sub-division: AEN, SAEN (monitoring, scope = the subtree); SSAE/WAY: SSAE (In-Charge), SK (Keeper), REQ (requester, own records only) (end user, scope = the store). Each lists its permission codes (see `seeds.py`). `create_office` makes the roles of the new office's level (`create_office_roles`); step `office_roles` gives older offices theirs.
**Role names**: `{post}-{display_code}` (`SSAE-CML`, `AEN-CML`, `CE-E`, `DG-HQ`); a DEN is its office key (`DEN1-CTG`, `DEN-LMH`). The rule is fixed; there is no setting for it (D-BR-082).
**Scope**: a subtree role that follows the tree (auto-include, no extras or excludes) is the core ORG_UNIT scope of the office's unit, so a new office is in reach at once. A store role (`SELF`) is the store's own unit. A role with extra or excluded offices, or with auto-include off, gets an explicit list of store warehouses (worked out by `services.refresh_role_scope`, kept current by `on_office_tree_changed` after every create, move, close or reopen, in one transaction). Without auto-include the list is a snapshot until the role is saved again.
**Reading scope** (`selectors.py`, the only place BR reads it): `user_scope`, `office_qs(user, org, permission?)`, `user_offices` (SSAE/WAY visible), `assert_office_access` (404 outside scope), `visible_office_or_404`, `user_profiles`, `user_dashboard_type` (highest of ADMIN, HQ, DEN, SUBDIV, INCHARGE, KEEPER, MOBILE; Admin when the person holds `br.org.manage`). An endpoint passes the permission code it enforces, so the scope is the one core gives for that code.
**Services**: `create_office_roles`, `create_missing_office_roles`, `create_role_for_office` (template or custom; core guards apply), `update_role_profile` (names, permissions via core `update_role`, dashboard, map flags, scope rule), `refresh_role_scope`, `on_office_tree_changed`, `change_office` (the API's one edit). Closing an office deactivates its roles; reopening reactivates them.
**API**: see `docs/API.md` (tree, office create/edit, office roles, `/br/me/scope/`). Office writes call core services as the system: `br.org.manage` and the caller's scope are the authorization (D-BR-017).
**Parent rule**: an office sits directly under the level above it (a store under a sub-division, not under HQ).

## Mini HRM (built in 1.4)
**Services** (`services_hrm.py`): `create_designation`, `update_designation`, `create_section`, `update_section`, `create_gang`, `update_gang`, `create_employee`, `update_employee`, `set_employee_active` (also closes the login), `create_login(employee, role_profiles, actor)`, `reset_login`, `deactivate_login`, `import_employees(csv)` (atomic, row-level errors). A mobile is stored as `01XXXXXXXXX` and must be unique, also against the login numbers of people without a staff record; e-mail is lower-cased and unique ignoring case. A gang must be in the employee's office; a moved employee loses the gang.
**Reading scope** (`selectors.py`): `hrm_scope` (union of the two HRM permissions), `employees_qs`, `sections_qs`, `gangs_qs`, `hrm_office_or_404`. Outside scope is 404.
**Change of post** (D-BR-109): `change_roles(employee, profiles, reach=offices)` replaces the office roles of a person with a login and tells them (`br.role.assigned`); `activate_login` opens a closed login. Screen: Users & roles, "Edit" and "Unlock login".

**Logins**: `notifiers.LoginNotifier` (setting `BR_LOGIN_NOTIFIER`) sends the message. If sending fails the account stays and the API says `link_sent: false`; use `/users/{id}/reset/` later.
**Command**: `import_employees --file x.csv [--dry-run]`. **Seed steps**: `designations` (40), `sections_gangs` (50), `demo_users` (60).
**Open points**: km notation `298/1` (asked under "Waiting for Bangladesh Railway" in `TODO.md`). The keeper may write a requisition for a requester (`br.req.raise_for`, 13.4).

## Organogram screen (built in 1.5)
**Route** `/br/org`, in the page table `frontend/src/routes/pageRoutes.tsx`. Menu: Master settings for `br.org.manage`, More (read-only) for `br.org.view` without manage.
**Layout** (`orgLayout.ts`, pure and unit-tested): bands from the offices' levels (colours by level from `theme/br/tokens.ts`; those in the API are not used, D-BR-144), a parent centred over its children, an office with no children takes a column, stores stacked under their sub-division with an elbow link. AEN and SAEN are one office, drawn as one box in one band (the mockup draws two).
**Viewport** (`useViewport.ts`): wheel zoom at the cursor, drag to pan, +/−/fit, opening view fits the height. Zone filter lists the top office's children. Legend counts come from the data. PDF/PNG uses the browser print dialog (print stylesheet shows only the chart).
**Drawer**: information for everyone with `br.org.view`; roles with holders need `br.roles.manage`; New office, Child office, Edit, Close and "Turn the store live" need `br.org.manage`; New role needs `br.roles.manage`; Assign user (makes the login) needs `br.hrm.manage`.
**Open points**: a role-template list endpoint (New role takes the post code as text).

## Users, roles and gangs screens (built in 1.6)
**Routes** (in `pageRoutes.tsx`): `/br/users` (`br.hrm.manage`; Users tab, Roles tab when `br.roles.manage`) and `/br/gangs` (either HRM permission). Menu: Master settings > Users & roles; More > Gangs for `br.hrm.manage_own`, an entry in Master settings for `br.hrm.manage` without it.
**Users**: table (name, designation, mobile, role chips, Active / Locked / No login), search, office and role-type filters, paged by the server. `UserForm` adds the employee and, with a role chosen and `br.hrm.manage`, the login (the message goes through the notifier). New password and Lock login per row.
**Role editor** (`RoleEditor.tsx`): dashboard, role type, scope mode, SSAE/WAY tree (ticks start from the scope default; the difference is saved as `extra_offices` and `excluded_offices`), auto-include, permission matrix built from the registry (module x view/create/approve, other codes as extra ticks; needs `rbac.role.view` to read the registry), map view/edit. Saving changes the role's core scope at once (D-BR-017).
**Gangs**: sections and gangs of a store; a person who reaches one store sees no picker.
**Photo and signature** (`PicturesDrawer.tsx`, `services_pictures.py`, D-BR-093): chosen in the new-user form or added later with the row's button; `br.hrm.manage` only.

## Acting persons screen (built in 12.3)
**Route** `/br/acting` (`br.acting.manage`), menu Master settings. A table of who acts for whom, and one form: post, person, first and last day, reason. Going live is a part of the office drawer of the organogram (`GoLivePanel.tsx`).

## Role changes in 12.3
CE, ACE, DEN, AEN and SAEN get `br.acting.manage`. SSAE gets `br.return.check`, which counts only in a store without a keeper. Run `br_sync_roles` on an installed system.

## Role changes in phase 9
REQ no longer holds `br.stock.view` (D-BR-095). AEN, SAEN and DEN hold `files.attachment.view` (D-BR-097). Run `br_sync_roles --prune` on an installed system.
