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

URLs: see `docs/DEPLOY.md`. Emails in dev arrive in Mailpit (http://localhost:8025 unless `MAILPIT_HOST_PORT` in `.env` moves it). Confirmed in 0.5: `seed_demo` creates exactly these 12 users in Keycloak (email `<username>@demo.invalid`, first name = username, last name = role); `orgadmin`, `abul` and `demo2admin` sign in through the browser (Playwright `seeded-users.spec.ts`). Since 1.3 `make seed` also creates their local user rows, their organization membership and role assignment (the Scope column; the warehouse parts WH-A/B/C arrive with 4.2), the standard roles of both organizations and the 20 + 11 employees. To check one: `docker compose exec backend python manage.py shell` then `selectors.effective_scope(user, org, "users.user.view")` from `core.rbac`.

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

<!-- Each later phase appends: ### <Module> (sub-phase N.x) with TC-<MOD>-NN rows -->

## Test run log
| Date | Version/tag | Tester | Passed / Failed | Notes / bugs raised |
|------|-------------|--------|-----------------|---------------------|
