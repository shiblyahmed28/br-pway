# Manual testing and demo guide: Smart Inventory

> ⚠️ The credentials below are **demo/test only**. `seed_demo` creates them in the **dev/demo Keycloak realm**.
> Never use them on a client production server, and never put real or production passwords in this file.
> Real secrets live in `.env`.
> In development the demo users sign in with username + password only: TOTP/email-OTP is not wired into the browser login yet (D-029, a later sub-phase makes it a per-organization choice). Run `make seed` once; it is safe to run again (users that exist are left as they are).

## Demo credentials (dev/demo realm only)
| Role | Username | Email (fake) | Password | Scope | What they can do |
|------|----------|--------------|----------|-------|------------------|
| Super Admin | superadmin | superadmin@demo.invalid | Demo@12345 | system | everything |
| Organization Admin | orgadmin | orgadmin@demo.invalid | Demo@12345 | Spectrum Demo Ltd. (all) | users, roles, settings, masters, reports |
| Store In-Charge | nazrul | nazrul@demo.invalid | Demo@12345 | Head Office unit (WH-A, WH-C) | all stock operations, approvals |
| Store Keeper | abul | abul@demo.invalid | Demo@12345 | WH-A | stock in/out, transfers, labels, scanning |
| Store Keeper | moinal | moinal@demo.invalid | Demo@12345 | WH-A | same as Abul |
| Store Keeper | hossain | hossain@demo.invalid | Demo@12345 | WH-B | same, WH-B only |
| Store Keeper | kamrul | kamrul@demo.invalid | Demo@12345 | WH-B | same, WH-B only |
| Supervisor | sumi | sumi@demo.invalid | Demo@12345 | WH-A + WH-B | view stock/reports, approve requisitions |
| Requisitioner | rahima | rahima@demo.invalid | Demo@12345 | Accounts Section | create own requisitions |
| Management | mgmt | mgmt@demo.invalid | Demo@12345 | whole organization | management dashboard, valuation |
| Gate Guard | guard | guard@demo.invalid | Demo@12345 | WH-A | verify gate passes |
| (second org) Org Admin | demo2admin | demo2admin@demo.invalid | Demo@12345 | DEMO-2 org only | used to prove organization isolation |

URLs: see `docs/DEPLOY.md`. Emails in dev arrive in Mailpit (http://localhost:8025 unless `MAILPIT_HOST_PORT` in `.env` moves it). Confirmed in 0.5: `seed_demo` creates exactly these 12 users in Keycloak (email `<username>@demo.invalid`, first name = username, last name = role); `orgadmin`, `abul` and `demo2admin` sign in through the browser (Playwright `seeded-users.spec.ts`). `orgadmin` is also a member of DEMO-2 (no role there; default stays Spectrum), the one person in two organizations. Since 1.3 `make seed` also creates their local user rows, their organization membership and role assignment (the Scope column; the warehouse parts WH-A/B/C arrive with 4.2), the standard roles of both organizations and the 20 + 11 employees. Since 3.1 `make seed` also creates, in both organizations, 13 units with six conversions, a category tree with SKU prefixes and three item types (see `docs/modules/masterdata.md`). Since 3.2 it also creates about 215 demo items per organization with Bangla names (A4 paper, ball pen, toner cartridge, laptop, ONU router, copper cable, register book, stapler and their variants) and three custom fields (`warranty_months` for assets, `grade`, `pack_note`). Try: `GET /api/v1/items/?search=কাগজ`, `?search=PL-0003` (legacy code), `?category=<id>`, `?cf.grade=A` as `orgadmin`. Since 3.3 it also creates 15 suppliers per organization (try `GET /api/v1/suppliers/?search=পদ্মা`), a party for every organization unit and employee, five customers or sites, two contractors and one external person (`GET /api/v1/parties/?search=rahim`, `?party_type=CUSTOMER`). Since 3.4 the screens are there (sign in as `orgadmin`): Items, Categories, Item types, Units, Brands, Manufacturers, Suppliers, Receivers, and under Administration Custom fields and the Setup checklist (`/admin/setup`). Search Items for `কাগজ` to see the Bangla search; the manual test cases for phase 3 come with 3.6. Since 3.5 `orgadmin` also has Excel import / export (Administration › Excel import / export, or the button on the Items page): download the template for Units, add a row under the grey example row, upload it, read the preview (nothing is saved yet), then Import now; upload the same file again to see the "already imported" warning and "No change". Export the current Items and upload that file back: every row says "No change". A file with a wrong cell shows the cell and a message in English or Bangla and offers the error file. Since 4.1 the API has warehouses, locations and location levels (`/api/v1/warehouses/`, `/locations/`, `/location-levels/`; see `docs/modules/warehouses.md`). Since 4.2 `make seed` also creates WH-A Central Store and WH-C Sylhet Site (Head Office) and WH-B Chattogram Depot (Chattogram Region) with small location trees (`A-01-R2-S3`) and six item policies in WH-A, and gives the demo users their warehouses: Abul and Moinal WH-A, Hossain and Kamrul WH-B, Sumi WH-A + WH-B, the guard WH-A, Nazrul A and C through Head Office. Since 4.3 the screens are there: Master data › Warehouses (list, then a warehouse with the tabs Locations, Team, Item policies and History; "Level names" button for the level names). Sign in as `orgadmin` to add a warehouse and use "Add many" for locations (for example prefix Z, from 1 to 50, 2 digits: 50 locations); sign in as `abul` to see only WH-A (WH-B by its address says "Warehouse not found"), as `sumi` for WH-A and WH-B, as `nazrul` for WH-A and WH-C (TC-SCOPE-01/02/05/06). Users > a person > Assign role now has the scope "Warehouses". The full manual test cases for phase 4 are written in 4.4. Nazrul also holds `warehouses.location.manage` and `warehouses.policy.manage`. To check one: `docker compose exec backend python manage.py shell` then `selectors.effective_scope(user, org, "users.user.view")` from `core.rbac`.

## Super admin bootstrap (empty database)
1. `make up && make migrate` (Keycloak and the database must be running).
2. `docker compose --profile dev exec backend python manage.py create_super_admin --email <real address> --username <name> --name "<Full Name>"` (on a server: `docker compose exec backend python manage.py create_super_admin ...`).
3. The command prints a one-time temporary password **once**. Sign in with it; Keycloak forces a new password immediately. Nothing stores it, and the command cannot show it again (run it with another username if it is lost, or use Keycloak's "forgot password").
4. As super admin, create the organization (`POST /api/v1/organizations/`), add yourself or others as members, then create users (`POST /api/v1/users/` with `X-Organization-Id`): each new user gets an e-mail link to choose a password (in dev: Mailpit).
5. Demo users (`make seed`) are separate: `seed_demo` creates them with the published demo password and does not need this command.

## Demo script (client walkthrough)
Follows the demo story in `REQUIREMENTS.md` §2. Run `seed_demo --reset` before every client demo. Filled in fully
in sub-phase 8.7; each phase's last sub-phase adds its steps.
1. Log in as **orgadmin** (username, then TOTP) → dashboard opens; switch theme (bottom of sidebar) and language.
2. … (added by sub-phase 8.7)

## Test cases by module
Each phase's final sub-phase ("manual tests and docs") adds a section here. IDs: `TC-<MODULE>-NN`.

### Core / Auth (sub-phases 0.3, 0.4)
| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| TC-AUTH-01 | Open the app, sign in as `orgadmin` with username and password (TOTP once it is enabled) | Dashboard opens; name, role and scope in the header | ☐ |
| TC-AUTH-02 | Sign out, sign in with the email address instead of the username | Works the same | ☐ |
| TC-AUTH-03 | Enter a wrong password 5 times | Keycloak locks the account temporarily | ☐ |
| TC-AUTH-04 | As `abul`, paste the URL of an admin page (e.g. `/admin/roles`) | "Not allowed" page; the API call returns 403 | ☐ |
| TC-AUTH-05 | Switch theme to Dark, reload the page | Dark theme kept | ☐ |
| TC-AUTH-06 | Switch to বাংলা | Menu, titles and buttons in Bangla; Bangla font renders | ☐ |
| TC-AUTH-07 | Open the app at 360 px width (phone) | Sidebar becomes a drawer; no horizontal scroll | ☐ |

### Organization isolation and scope (sub-phases 1.6, 4.4)
| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| TC-SCOPE-01 | As `abul`, open the warehouse list | Only WH-A | ☐ |
| TC-SCOPE-02 | As `abul`, open WH-B by its URL (screens from 4.3; the API `GET /api/v1/warehouses/<WH-B id>/` works now) | "Not found" (API 404) | ☐ |
| TC-SCOPE-05 | As `nazrul`, list the warehouses (4.2 API) | WH-A and WH-C (Head Office); not WH-B | ☐ |
| TC-SCOPE-06 | As `sumi`, list the warehouses and open WH-C | WH-A and WH-B only; WH-C is "Not found" | ☐ |
| TC-SCOPE-03 | As `sumi`, stock report for "Ball pen, blue" | WH-A 100 + WH-B 200 = 300; WH-C absent | ☐ |
| TC-SCOPE-04 | As `demo2admin`, search for a Spectrum Demo item SKU | Nothing found | ☐ |

### Organizations (sub-phases 1.1, 1.5)
| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| TC-ORG-01 | Sign in as `demo2admin`; look at the header and open Users | Header shows DEMO-2; only DEMO-2 users listed, none of Spectrum's | PASS (`phase1-cases.spec.ts`) |
| TC-ORG-02 | As `demo2admin`, open Organization units | No Spectrum "Head Office" unit | PASS (automated) |
| TC-ORG-03 | As `orgadmin`, open Organization → change the brand colour to a pale yellow | Message "Too light", Save refused; a dark green saves | PASS (vitest `organizations.test.tsx`) |
| TC-ORG-04 | As `orgadmin`, open Organization units, select a unit, add a child, move it under another unit, then under itself | Child appears; move works; move under itself is refused | PASS (vitest + API tests; cycle = 400) |
| TC-ORG-05 | Open the header organization switcher as a user of two organizations | Both listed; choosing one changes the data shown and is remembered after reload | PASS (vitest `orgPrefs.test.tsx`); by hand: `orgadmin` is also a member of DEMO-2 (seeded since the phase 1 close) |
| TC-ORG-06 | As `orgadmin`, create a cost centre and a fiscal year overlapping an existing one | Cost centre created; overlapping year refused (409) | PASS (API tests `test_cost_centre_lifecycle`, `test_fiscal_year_create_list_and_validation`) |
| TC-ORG-07 | Add a second membership for a user and mark it default | Only one default per user; deactivating the default promotes another | PASS (API/service tests) |

### Users (sub-phases 1.2, 1.5)
| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| TC-USR-01 | As `orgadmin`, open Users | 10+ users, `abul` and `nazrul` listed, `demo2admin` not | PASS (automated) |
| TC-USR-02 | Create a user; open Mailpit | E-mail with a set-password link; the user sets a password and signs in | PASS (`users-roles.spec.ts`) |
| TC-USR-03 | Open a user, tab Roles, assign "Store In-Charge"; the user reloads | The user's menu gains "Users" | PASS (`users-roles.spec.ts`) |
| TC-USR-04 | Deactivate a user (type the username to confirm) | User shows Inactive and cannot sign in; history kept; Reactivate works | PASS (vitest `accounts.test.tsx`, API tests) |
| TC-USR-05 | Change theme to Green in Preferences, sign in from another browser | Green theme there too | PASS (automated; found BUG-002) |
| TC-USR-06 | Switch to বাংলা, open Users | Bangla headings and buttons | PASS (automated) |
| TC-USR-07 | Open the app at 360 px on Users, Employees, Roles, Units, Preferences in all four themes | No sideways scroll | PASS (`users-roles.spec.ts`) |
| TC-USR-08 | Open My profile (user menu) | Username, name, e-mail, organizations and permission count shown; no password field | PASS (vitest `accounts.test.tsx`) |
| TC-USR-09 | As `orgadmin`, Employees: create, edit, deactivate an employee | Row appears, changes, shows Inactive; employee number cannot be edited | PASS (vitest + API tests `test_employees_api.py`) |
| TC-USR-11 | As an admin of one organization, change the e-mail of, reset, or deactivate a user who also belongs to another organization; also add such a user as a member | Refused 403 `shared_user`; a super admin may | PASS (`test_identity_guards.py`) |
| TC-USR-10 | Open a user, Reset password (type the username) | "The reset e-mail was sent"; Mailpit has the link; the app never shows a password | PASS (vitest + `users-roles.spec.ts` e-mail flow) |

### Roles and scope (sub-phases 1.3, 1.4, 1.5)
| ID | Steps | Expected | Result |
|----|-------|----------|--------|
| TC-RBAC-01 | As `abul`, look at the menu | No Users or Roles link | PASS (automated) |
| TC-RBAC-02 | As `abul`, open `/admin/roles` and `/admin/users` by URL | "You are not allowed to open this page"; API returns 403 | PASS after BUG-001 |
| TC-RBAC-03 | As `orgadmin`, open Roles, pick Store Keeper | Permissions grouped by module with Sensitive marks; assignments card lists `abul` | PASS (automated) |
| TC-RBAC-04 | As `nazrul` (Head Office scope), open Users | Only users of Head Office and below; no "New user" button | PASS after BUG-003 |
| TC-RBAC-05 | As an editor without a permission, add it to a role | 403 `cannot_grant`, message in the current language | PASS (vitest + API tests) |
| TC-RBAC-06 | Assign yourself a role | Refused (`self_assignment`) | PASS (API tests) |
| TC-RBAC-07 | Assign a role with a valid-until date before the valid-from date, then with a sensible range | End before start refused (400 `range`); a sensible range accepted, and the assignment grants nothing before its start or after its end | PASS (`test_invalid_input`, `test_validity_dates_are_inclusive_and_future_assignments_wait`) |
| TC-RBAC-09 | As a unit-scoped role editor, widen a role's scope, add a permission you hold only in your unit to an organization-wide role, deactivate it, or edit a role you hold yourself | Refused 403 (`cannot_grant` / `self_assignment`) | PASS (`test_role_edit_guards.py`) |
| TC-RBAC-08 | Open a user, tab Roles | Assignments with scope chips and the permission count (effective access) | PASS (vitest `accounts.test.tsx`) |

<!-- Each later phase appends: ### <Module> (sub-phase N.x) with TC-<MOD>-NN rows -->

### Audit and sessions (sub-phases 2.1, 2.4; includes attachments and the logo)
| ID | Steps | Expected | Result |
|---|---|---|---|
| TC-AUD-01 | As `orgadmin`, change anything (e.g. an employee's designation), then `GET /api/v1/audit-logs/` | The newest entry names you, the action, and only the changed fields with before/after | PASS (`test_service_coverage.py`, `test_api.py`) |
| TC-AUD-02 | Sign in as `abul`, wait 5 minutes (or run the task `audit.sync_login_events`), `GET /api/v1/me/login-events/` | A `LOGIN` row with time and IP; running the task again adds nothing | PASS (dev stack 2026-12-18, `test_login_events.py`) |
| TC-AUD-03 | Sign in as `abul` in one browser; as `orgadmin` `POST /api/v1/users/<abul id>/force-logout/`; reload as `abul` | 204; `abul`'s next request is 401 and they must sign in again; signing in again works | PASS (dev stack 2026-12-18, `test_sessions.py`) |
| TC-AUD-04 | As `orgadmin`, `POST /api/v1/attachments/` with a PDF on the organization, then `GET …/download-url/` and open the URL | The file downloads; the same URL is 404 after 5 minutes | PASS (dev stack 2026-12-18; expiry: `test_the_link_expires_after_five_minutes`) |
| TC-AUD-05 | As `orgadmin`, open Administration › Audit log, filter by record type "User" | Entries newest first with the changed fields as before → after; "Load more" adds older ones | PASS (`audit.test.tsx`, Playwright `admin-phase2.spec.ts`) |
| TC-AUD-06 | Sign in as `abul` in a second browser; as `orgadmin` open Sessions, press Force logout on `abul`'s newest row and type `abul` | Without reloading, `abul` presses the bell and lands on the sign-in form; `orgadmin` stays signed in | PASS (Playwright, two browser contexts) |
| TC-AUD-07 | As `orgadmin`, Organization › Logo › Upload a PNG | The sidebar shows it on every page; Remove brings the "SI" mark back | PASS (Playwright `admin-phase2.spec.ts`, `test_attachments.py::TestOrganizationLogo`) |
| TC-AUD-08 | As `orgadmin` upload a PDF on the organization; as `demo2admin` open that attachment, its download link, an `orgadmin` audit entry, and the audit and session lists | 404 for each; the lists hold nothing of Spectrum Demo | PASS (dev stack 2026-12-18, live calls; `test_api.py` isolation tests) |
| TC-AUD-09 | Try to `UPDATE` or `DELETE` an audit row (SQL, ORM, `bulk_update`) | Refused by the Postgres trigger and by the Python guard | PASS (`test_append_only.py`; the live SQL attempt was not run on the dev database) |
| TC-AUD-10 | As a reader whose scope is one unit, open the audit log, sign-in history and sessions | Only entries and people of that unit; another unit's object is 404 | PASS (`test_a_unit_scoped_reader_sees_only_their_units`, `test_login_events_follow_the_unit_scope`, `test_outside_the_unit_scope_is_404`) |
| TC-AUD-11 | As `orgadmin` upload `run.exe` renamed to `.pdf`, then an 11 MB PDF | 400 `type_not_allowed`, then 400 `too_large`; nothing stored | PASS (dev stack 2026-12-18, live calls) |
| TC-AUD-12 | Change something with a password-like field (SMTP password, a secret setting); read the audit log | The value is masked (`***`) at any depth; the text of the secret appears nowhere | PASS (`test_record.py` masking tests, `test_the_audit_log_never_holds_the_password`; live: the 50 newest entries hold no secret text) |
| TC-AUD-13 | As `orgadmin`, open Administration › Sign-in history; filter by "Failed attempt" | Newest first, each row with time, user, event, IP, device and place; the filter is sent to the server; an empty list says so | PASS (`audit.test.tsx` "names the event and the device") |
| TC-AUD-14 | As any user open the user menu › My sessions and › My sign-ins | Only my own rows (no user column on sign-ins); "End session" asks me to type my user name; an empty list says so | PASS (`audit.test.tsx` `MySessionsPage`, `MyLoginsPage`) |
| TC-AUD-15 | As `orgadmin`, open the Organization page, an organization unit and a user (History tab) | A History panel with the entries of that record only, and an Attachments panel on the first two; without `audit.log.view` / `files.attachment.view` the panels are absent | PASS for the components (`audit.test.tsx` `AuditTrail`, `AttachmentList`); their placement on the three pages is checked by hand only (no page-level test) |

### Master Settings (sub-phases 2.2, 2.4; includes modules, terminology, numbering)
| ID | Steps | Expected | Result |
|---|---|---|---|
| TC-SET-01 | As `orgadmin`, `PUT /api/v1/settings/org.date_format/` with `{"value": "YYYY-MM-DD"}`, then with `{"value": null}` | First the value with source `ORGANIZATION`, then the default with source `DEFAULT`; DEMO-2 is unaffected | PASS (`TestSettings`) |
| TC-SET-02 | As `orgadmin`, `PUT /api/v1/feature-flags/rfid/` with `{"enabled": true}` | On for this organization only; a module that is off answers 404 on its endpoints | PASS (`TestFeatureFlags`, `test_modules.py`) |
| TC-SET-03 | As `orgadmin`, `POST /api/v1/terminology/` with `{"key": "menu:warehouses", "text_en": "Stores"}` | 201; every member gets it from `GET /api/v1/terminology/`; the screens use it from 2.4 | PASS (`TestTerminology`) |
| TC-SET-04 | 20 documents take a number at the same moment, 5 more fail after taking one | Numbers 1 to 20, no gap and no duplicate | PASS (`test_gap_free_under_20_concurrent_allocations`) |
| TC-SET-05 | As `orgadmin`, Master Settings › Date format › YYYY-MM-DD › Save; open Audit log; then Reset to inherited | The row says "Set at Organization", every date on screen reads `2026-12-18 10:30`; after the reset it says "Product default" and dates read `18/12/2026 10:30` | PASS (Playwright) |
| TC-SET-06 | As `orgadmin`, Terminology › Change a label: `menu:item.warehouses` → "Stores" | The sidebar says "Stores" at once (and after a reload); removing the override brings "Warehouses" back | PASS (`settings.test.tsx` `applyTerminology`) |
| TC-SET-07 | As `orgadmin`, Numbering › New series: type `requisition`, prefix `REQ` › Save; edit the prefix | The series is listed with pattern `{PREFIX}-{YYYY}-{SEQ:6}` and next number 1; the counter itself cannot be edited | PASS (`settings.test.tsx` "creates a series", `test_api.py` number series) |
| TC-SET-08 | In Master Settings open a secret setting | The field is a password input, empty, saying only that a value is saved; the API never returns it | PASS (`settings.test.tsx` "a secret is write-only", `test_secrets.py`) |
| TC-SET-09 | As `orgadmin` set a value at level SYSTEM; set `files.max_upload_mb` to 500 | 403; 400 (the limit is 25); the Master Settings level switch is shown to a super admin only | PASS (dev stack 2026-12-18, live calls; `test_system_level_is_for_a_super_admin`) |
| TC-SET-10 | As a member with no permission, `GET /api/v1/display-settings/` and `/feature-flags/`; try `GET /settings/` | The first two answer, the last is 403 | PASS (`test_display_settings.py`, role matrix) |
| TC-SET-11 | As `orgadmin`, open Master Settings › Modules and switch a module on, then Reset | The switch changes at once; the source says "Set at Organization" and goes back to the default after Reset; a member without the manage permission sees the switches disabled | PASS (`settings.test.tsx` "turns a module off for the organization") |

### Notifications (sub-phases 2.3, 2.4; includes e-mail settings)
| ID | Steps | Expected | Result |
|---|---|---|---|
| TC-NTF-01 | As `orgadmin`, `POST /api/v1/users/<abul id>/reset-password/`; open Mailpit; as `abul`, `GET /api/v1/notifications/` | Within seconds: the e-mail in Mailpit, an in-app notification for `abul`, a `SENT` row in `GET /api/v1/notification-deliveries/` | PASS (dev stack 2026-12-18, `test_fan_out.py`) |
| TC-NTF-02 | As `orgadmin`, `POST /api/v1/email-config/test/` with `ADMIN_NOTIFICATION_EMAIL` set | `{"sent": true}` and the message in Mailpit with that address as BCC | PASS (`test_the_test_email_reaches_mailpit_with_the_admin_bcc`) |
| TC-NTF-03 | Stop Mailpit, trigger TC-NTF-01 again | The delivery is retried and ends as `FAILED` with a short reason | PASS (`test_a_failed_delivery_is_retried_then_logged_as_failed`) |
| TC-NTF-04 | As `orgadmin`, Master Settings › E-mail › type an address › Send test email | "The test e-mail was sent." and the message is in Mailpit (http://localhost:18025) for that address | PASS (Playwright) |
| TC-NTF-05 | As `orgadmin`, Notification rules › Wording › pick "Role given" › Preview | The text shows each variable as `[name]`; nothing is saved until Save | PASS (`notifications.test.tsx`, `test_api.py::TestTemplatePreview`) |
| TC-NTF-06 | As `abul`, with an unread notification, press the bell | The count shows, the drawer lists it in bold, opening it marks it read and the count drops | PASS (`notifications.test.tsx`) |
| TC-NTF-07 | Trigger the same event twice inside a rule's throttle window | One message; the second is logged as `SKIPPED` | PASS (`test_throttling_skips_a_second_message_inside_the_window`) |
| TC-NTF-08 | Make a rule for a private event (password reset) naming other people | Only the person the event is about is notified | PASS (`test_a_private_event_reaches_only_its_person_whatever_the_rule_says`) |
| TC-NTF-09 | As `orgadmin`, E-mail settings › enter a password › Save; reload the page and the API | The field is empty and the answer says `has_password`; changing the host asks for the password again; without `FIELD_ENCRYPTION_KEY` on the server the save is 503 with a clear message | PASS (`TestEmailConfig` tests, `notifications.test.tsx`; live on the dev stack the 503 was seen because the dev `.env` has no key) |
| TC-NTF-10 | As `demo2admin`, open a notification rule, template or delivery of Spectrum Demo | 404 | PASS (`test_other_organization_is_404` for each) |
| TC-NTF-11 | As `abul`, open the user's notification list (bell › View all notifications) and press Mark all read | Newest first, unread in bold; the count in the bell drops to 0; an empty list says so | PASS (`notifications.test.tsx` `NotificationsPage`) |
| TC-NTF-12 | As `orgadmin`, Notification rules › New rule: pick an event, tick E-mail and "The person it is about", Save; then edit its name and switch it off | The rule is listed with its channels and recipients; a private event offers only "the person it is about" | PASS (`notifications.test.tsx` "creates a rule…", "edits a rule", "lists rules and turns one off") |
| TC-NTF-13 | As `orgadmin`, Notification rules › E-mail log | Each delivery with time, event, address, status and a short reason when it failed; filter by status | PASS (`notifications.test.tsx` "the e-mail log tab…") |
| TC-UI-01 (every phase 2 screen) | Open every phase 2 screen at 360 px in Classic, Light, Dark, Green, in English and Bangla | No sideways scrolling, headings readable | PASS (Playwright, 13 screens × 4 themes + Bangla) |

### Master data (sub-phases 3.1–3.4)
| ID | Steps | Expected | Result |
|---|---|---|---|
| TC-MD-01 | As `orgadmin`, open Setup checklist (`/admin/setup`) | Each step shows Done or To do from the real data (units, categories, item types, items, roles, e-mail); warehouses, locations and opening stock say "Later phase" | PASS (`masterdata.test.tsx` "marks each step done or to do", `masterdata-phase3.spec.ts` phone-width case) |
| TC-MD-02 | Units: New unit with code `U123456`, then add the same code again, then Deactivate it | First saved and listed; the second shows "already used" in the dialog; the row becomes Inactive (nothing is deleted) | PASS (live: `phase3-cases.spec.ts` TC-MD-02; `test_api.py` duplicate code 409) |
| TC-MD-03 | Units › Conversions: BOX → PCS factor 12; try KG → PCS; try the reverse of an existing rule | 12 works; KG → PCS is 400 `cross_class`; the reverse is 409 `duplicate_conversion`; `convert(1, BOX, PCS)` is exactly 12 and back | PASS (`test_services.py` `test_the_result_rounds_half_up_at_six_places`, `test_across_classes_without_an_item_rule_is_400`, `test_a_rule_for_one_item_wins_and_is_the_only_way_across_classes`) |
| TC-MD-04 | Categories: drag Paper under Electrical, then try to drop Stationery under its own child, and use Move on a phone | The subtree and the paths move; the cycle is refused (400 `cycle`); the Move dialog does the same | PASS (`masterdata.test.tsx` "moves a category from the dialog", `test_services.py` `test_a_category_moved_under_its_own_descendant_is_400`) |
| TC-MD-05 | Create an item without an SKU in a category with prefix `PAP`; create another; type an SKU that is taken | `PAP-00001`, `PAP-00002`; the taken SKU is 409 `duplicate_code`; the SKU never changes on edit; 20 simultaneous creations get 20 different numbers | PASS (`test_items.py` `test_the_sku_comes_from_the_category_prefix_and_counts_up`, `test_twenty_concurrent_creations_get_twenty_different_consecutive_skus`, `test_the_sku_never_changes`) |
| TC-MD-06 | Items: search the Bangla word `কাগজ`, an SKU fragment in lower case, and an old code `PL-0003` | Each finds the right items; the search never shows another organization's items | PASS (live: `phase3-cases.spec.ts` TC-MD-06; `test_search.py`, `test_an_item_search_never_crosses_organizations`) |
| TC-MD-07 | Item form: add a custom field (e.g. a required text), create an item without it, then with it; open the item's Custom fields tab | Without it the form shows the error under that field; with it the item is saved and the tab shows the value; deactivating the field hides it | PASS (live: `masterdata-phase3.spec.ts` first case; `masterdata.test.tsx`, `test_custom_fields.py`) |
| TC-MD-08 | Suppliers: New supplier with a Bangla name; search by the Bangla name; set a rating of 6 | Saved and found; rating 6 is 400; no bank account fields exist | PASS (live: `phase3-cases.spec.ts` TC-MD-08; `test_suppliers_api.py`) |
| TC-MD-09 | Receivers: list; filter by type Employee; rename an employee, then look at their party | Linked parties show the linked record's current name; a linked party takes no names of its own (400 `linked_party`) | PASS (`test_parties.py`, `test_suppliers_api.py` parties cases) |
| TC-MD-10 | On an item that has stock movements, try to change the tracking mode or base unit | The fields are disabled with the reason; the API answers 422 `locked_after_movements`; the database trigger refuses a direct change | PASS (`masterdata.test.tsx` "locks tracking mode and base unit", `test_items.py` `test_after_movements_changing_tracking_is_422_and_nothing_changes`) |
| TC-MD-11 | Deactivate a category that an item uses, then create a new item in it; open the old item | The new item is 400 `inactive`; the old item keeps working and can be edited | PASS (`test_items.py` `test_a_deactivated_category_is_rejected_for_a_new_item`, `test_an_existing_item_keeps_working_after_its_category_was_deactivated`) |
| TC-MD-12 | As `demo2admin`, open an item, supplier, party, unit or custom field of Spectrum Demo by id | 404 for every one; lists never show them | PASS (`tests/isolation/test_masterdata_isolation.py`, ten kinds) |
| TC-MD-13 | As a member with only `masterdata.item.view`, open the item list and try New item, Edit and Units | The list opens; New item and Edit are not shown; the API answers 403 to writes; a unit-scoped member gets 403 `scope_too_narrow` | PASS (`test_items_api.py` `test_create_and_edit_are_separate_permissions`, `test_a_narrow_role_cannot_write`; `masterdata.test.tsx` "has no New item button") |
| TC-MD-14 | Open every master data screen at 360 px in Classic, Light, Dark, Green and in Bangla | No sideways scrolling; headings readable; loading, empty and error states exist | PASS (live: `imports-phase3.spec.ts` 360 px case, 12 screens × 5; plus a Chrome look at Items in Green and the import screen in Dark with Bangla) |
| TC-MD-15 | Run `make seed` twice | The second run adds nothing; both organizations have 13 units, the category tree, about 215 items with Bangla names, 15 suppliers and the parties | PASS (`test_seed.py` `test_the_second_run_adds_nothing_and_both_organizations_are_seeded`) |
| TC-MD-16 | Item types, Brands, Manufacturers: create one of each, change its name, Deactivate, then Reactivate; try the same code twice | Each is saved and listed; the code is never sent when changing; the row becomes Inactive and back; the second code is 409 `duplicate_code` | PASS (`masterdata.test.tsx` "creates a brand and never sends the code when changing one"; `apps/masterdata/tests/test_api.py::TestEveryMaster`, which runs for every master kind) |
| TC-MD-17 | On an item: open the Attachments and Audit tabs; upload a small PDF; try a member with only `masterdata.item.view` and another organization's admin | The file is listed and the change shows in Audit; the second user is refused; the other organization gets 404 | PASS (`apps/masterdata/tests/test_attachments.py`: `test_an_item_or_supplier_takes_an_attachment_and_lists_it`, `test_another_organization_gets_404`, `test_the_records_own_view_permission_is_needed`, `test_a_unit_scoped_member_cannot_reach_master_data_attachments`; the Audit tab is the shared `AuditTrail` component) |
| TC-MD-18 | Open a form that uses the item, supplier or receiver picker; type part of a name in English or Bangla | The list narrows as you type and the chosen record shows by name (a receiver also shows its type) | PASS (`masterdata.test.tsx` "ItemPicker", "SupplierPicker and PartyPicker") |

### Imports (sub-phase 3.5)
| ID | Steps | Expected | Result |
|---|---|---|---|
| TC-IMP-01 | As `orgadmin`, Excel import / export › Units › download the template; open it | Sheets Data, Help and Lists; the header is `English / বাংলা`, a grey example row starting with `#`, drop-downs for the fixed lists | PASS (`test_imports.py` `test_a_template_has_the_columns_an_example_and_lists`, `test_api.py` downloads) |
| TC-IMP-02 | Upload a CSV with one new unit; read the preview; press Import now | The preview says "The check is done and nothing was saved" and shows one New row; after Import now: "The import is finished" and the job is in the history; the unit exists | PASS (live: `imports-phase3.spec.ts` first case; `test_upload_check_commit_with_the_background_tasks`) |
| TC-IMP-03 | Upload the same file again | A warning "This exact file was already imported", the row says No change, Import now is disabled | PASS (live: `imports-phase3.spec.ts` first case; `test_the_same_file_again_warns_that_it_was_imported`) |
| TC-IMP-04 | Export the current Items and upload that file back | 0 new, 0 changed, 0 errors; nothing to import (a round trip changes nothing) for all nine kinds | PASS (live: `phase3-cases.spec.ts` TC-IMP-04; `test_export_then_import_changes_nothing_for_every_kind`) |
| TC-IMP-05 | Upload a file with a wrong row (empty name, class `NOT_A_CLASS`) in each mode | The row shows the cell and a message in English or Bangla; Import now is disabled in "Import nothing"; "Import the good rows" imports the others; the error file has the Errors and Data sheets | PASS (live: `imports-phase3.spec.ts` second case; `test_per_row_imports_the_good_rows_and_reports_the_bad`, `test_the_error_file_lists_every_problem_in_both_languages_and_the_failed_rows`) |
| TC-IMP-06 | Switch to Bangla and open the import screen | Heading, steps, buttons, statuses and the history are in Bangla | PASS (live: `phase3-cases.spec.ts` TC-IMP-06; Chrome look in Dark) |
| TC-IMP-07 | Categories file with a child before its parent, and a path that would move a category | The child is created after its parent; the move is refused (`moved`) | PASS (`test_imports.py` `test_a_parent_category_made_earlier_in_the_file_is_found`, `test_categories_by_path`) |
| TC-IMP-08 | Items file with custom field columns `cf.<code>`, a wrong choice, and a cleared cell | The right value is saved; the wrong one is an error on that column; a cleared cell clears the value | PASS (`test_custom_field_columns_for_items_and_suppliers`) |
| TC-IMP-09 | As a member with `imports.job.run` only, then with item permissions only, then both; and as a unit-scoped member | 403 for the first two; 201 for both together (items only; suppliers still 403); 403 `scope_too_narrow` for the unit-scoped member | PASS (`test_api.py` `TestPermissions`) |
| TC-IMP-10 | As `demo2admin`, open an import job of Spectrum Demo (detail, rows, error file, commit, discard) | 404 for each; never listed | PASS (`test_another_organizations_job_is_404_and_never_listed`, `test_imports_isolation.py`) |
| TC-IMP-11 | Import 1,000 items; for the record 10,000 | 1,000 items check and import within the test's budget (100 ms an item; 30-44 ms measured); 10,000 took 594 s and 563 s (about 58 ms an item): the prompt's "under 2 minutes" is not met, see D-048 (10) | PASS for 1,000 (`test_volume.py`); known gap for 10,000 (measured 2026-12-18) |

## Test run log
| Date | Version/tag | Tester | Passed / Failed | Notes / bugs raised |
|------|-------------|--------|-----------------|---------------------|
| 2026-12-18 | 3.6 (master) | Claude (live Playwright on the dev stack, Chrome, pytest, vitest) | 26 passed / 0 failed (TC-MD-01..15, TC-IMP-01..11; TC-IMP-11 passes for 1,000 items, 10,000 is a known gap) | Bugs found while building 3.5 and fixed with tests: the preview showed "Waiting" rows because rows were read before the check finished (`imports.test.tsx` regression test), radio buttons laid out wrongly by a shared CSS rule; TC-USR-01 (phase 1) made robust against e2e users filling the first page. Not run live: TC-MD-03, 05, 09..13 (automated tests only, cited). |
| 2026-12-18 | 2.5 (master) | Claude (live calls on the dev stack, Playwright, pytest, vitest) | 33 passed / 0 failed after fixes (TC-AUD-01..12, TC-SET-01..10, TC-NTF-01..10, TC-UI-01) | BUG-004 (stale Logo field and a clashing translation key on the Organization page; fixed with a test). Not run live: TC-AUD-09 on the dev database (automated test only), TC-NTF-09 saving a password (the dev `.env` has no `FIELD_ENCRYPTION_KEY`; set it, see DEPLOY.md). |
| 2026-12-18 | Phase 2 audit | Claude (pytest, vitest) | 40 passed / 0 failed (adds TC-AUD-13..15, TC-SET-11, TC-NTF-11..13) | Gaps found by the audit: screens without a functional case, audit rows of terminology/number series not asserted; fixed with tests |
| 2026-12-18 | 1.6 (master) | Claude (automated + vitest) | 18 passed / 0 failed after fixes | BUG-001 no "not allowed" page, BUG-002 new browser ignored server preferences, BUG-003 seeder left demo profiles without a unit (all fixed with tests). TC-AUTH-01..07 and TC-SCOPE-* belong to other phases. |
