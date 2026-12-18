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

URLs: see `docs/DEPLOY.md`. Emails in dev arrive in Mailpit (http://localhost:8025 unless `MAILPIT_HOST_PORT` in `.env` moves it). Confirmed in 0.5: `seed_demo` creates exactly these 12 users in Keycloak (email `<username>@demo.invalid`, first name = username, last name = role); `orgadmin`, `abul` and `demo2admin` sign in through the browser (Playwright `seeded-users.spec.ts`). `orgadmin` is also a member of DEMO-2 (no role there; default stays Spectrum), the one person in two organizations. Since 1.3 `make seed` also creates their local user rows, their organization membership and role assignment (the Scope column; the warehouse parts WH-A/B/C arrive with 4.2), the standard roles of both organizations and the 20 + 11 employees. Since 3.1 `make seed` also creates, in both organizations, 13 units with six conversions, a category tree with SKU prefixes and three item types (see `docs/modules/masterdata.md`). Since 3.2 it also creates about 215 demo items per organization with Bangla names (A4 paper, ball pen, toner cartridge, laptop, ONU router, copper cable, register book, stapler and their variants) and three custom fields (`warranty_months` for assets, `grade`, `pack_note`). Try: `GET /api/v1/items/?search=কাগজ`, `?search=PL-0003` (legacy code), `?category=<id>`, `?cf.grade=A` as `orgadmin`. Since 3.3 it also creates 15 suppliers per organization (try `GET /api/v1/suppliers/?search=পদ্মা`), a party for every organization unit and employee, five customers or sites, two contractors and one external person (`GET /api/v1/parties/?search=rahim`, `?party_type=CUSTOMER`). Since 3.4 the screens are there (sign in as `orgadmin`): Items, Categories, Item types, Units, Brands, Manufacturers, Suppliers, Receivers, and under Administration Custom fields and the Setup checklist (`/admin/setup`). Search Items for `কাগজ` to see the Bangla search; the manual test cases for phase 3 come with 3.6. Since 3.5 `orgadmin` also has Excel import / export (Administration › Excel import / export, or the button on the Items page): download the template for Units, add a row under the grey example row, upload it, read the preview (nothing is saved yet), then Import now; upload the same file again to see the "already imported" warning and "No change". Export the current Items and upload that file back: every row says "No change". A file with a wrong cell shows the cell and a message in English or Bangla and offers the error file. To check one: `docker compose exec backend python manage.py shell` then `selectors.effective_scope(user, org, "users.user.view")` from `core.rbac`.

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
| TC-SCOPE-02 | As `abul`, open a WH-B document by its URL | "Not found" (API 404) | ☐ |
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

## Test run log
| Date | Version/tag | Tester | Passed / Failed | Notes / bugs raised |
|------|-------------|--------|-----------------|---------------------|
| 2026-12-18 | 2.5 (master) | Claude (live calls on the dev stack, Playwright, pytest, vitest) | 33 passed / 0 failed after fixes (TC-AUD-01..12, TC-SET-01..10, TC-NTF-01..10, TC-UI-01) | BUG-004 (stale Logo field and a clashing translation key on the Organization page; fixed with a test). Not run live: TC-AUD-09 on the dev database (automated test only), TC-NTF-09 saving a password (the dev `.env` has no `FIELD_ENCRYPTION_KEY`; set it, see DEPLOY.md). |
| 2026-12-18 | Phase 2 audit | Claude (pytest, vitest) | 40 passed / 0 failed (adds TC-AUD-13..15, TC-SET-11, TC-NTF-11..13) | Gaps found by the audit: screens without a functional case, audit rows of terminology/number series not asserted; fixed with tests |
| 2026-12-18 | 1.6 (master) | Claude (automated + vitest) | 18 passed / 0 failed after fixes | BUG-001 no "not allowed" page, BUG-002 new browser ignored server preferences, BUG-003 seeder left demo profiles without a unit (all fixed with tests). TC-AUTH-01..07 and TC-SCOPE-* belong to other phases. |
