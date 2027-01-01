# Structure and architecture: BR P-Way MMS

## How the parts fit
```mermaid
flowchart TB
  subgraph BASE[Base apps]
    C1[core: organisation, offices, accounts, roles and scope, audit, settings, notifications, files]
    C2[apps: masterdata, warehouses, inventory ledger + posting, imports, workflow]
  end
  subgraph BR[BR apps]
    B1[br_org] --> C1
    B2[br_comms] --> C1
    B3[br_items] --> C2
    B4[br_store] --> C2
    B5[br_transfer] --> C2
    B6[br_purchase] --> C2
    B7[br_reports] --> C2
    B8[br_dash] --> C2
    B9[br_map] --> B1
    B10[br_mobile UI only] --> B4
  end
```
BR apps call the **services and selectors** of the base apps, register settings, permissions, events, approver rules and reports, and add their own models. Everything belongs to this project and may be changed when a step needs it; stock still moves only through `inventory/services/posting.py`, and for a BR store only on the routes `/api/v1/br/` and `/api/v1/approvals/` (`inventory/services/door.py`).

## Runtime
```mermaid
flowchart LR
  U[Browser / phone PWA] --> N[Nginx]
  N --> F[React build]
  N --> A[Django + DRF API]
  N --> T[/maps/bangladesh.pmtiles static, range requests/]
  A --> D[(PostgreSQL)]
  A --> R[(Redis)] --> W[Celery worker + beat: OTP, notifications, monthly return, reports]
  A --> X[Adapters: EmailAdapter Mailpit/Gmail, SmsAdapter mock/CloudXino, MapImport]
```
Login: mobile number and password, then a code (`br_login`, D-BR-125) → session → scoped data. Files (attachments, generated PDFs) use core `files` (volume, signed URLs).

## Folder map (BR parts)
```
backend/apps/
  br_org/        models (OfficeLevel, Office, OfficeRoleTemplate, BrRoleProfile, Designation, Employee, Section, Gang, ActingAssignment),
                 naming.py (shown names), holders.py (who holds a post now), services_acting.py, golive.py (states, checks)
                 services.py (create_office, sync_org_unit, create_office_roles, assign_user, scope helpers)
                 selectors.py (user_offices(user), office_qs(user), assert_office_access)
                 management/commands/ (seed_br_org, import_employees)
  br_comms/      adapters/email.py, adapters/sms/{base,mock,cloudxino}.py, adapters/push/{base,mock,fcm}.py, devices.py (phones)
                 otp.py (OtpService: codes for a stock out) · notifier.py (login messages) · notify/ (catalogue, matrix, render, dispatch, log)
  br_login/      services.py (the login steps), services_guard.py (lock, limits), services_password.py, services_session.py (cookie, tokens, devices),
                 authentication.py, tasks.py, management/commands/ (set_login_password, list_login_numbers)
  br_items/      BrItemProfile, ItemOfficeSetting, ReorderLevel, CleanupBatch/Row, OpeningSession/Line
  br_store/      StoreSettings helpers, PostLimit, WorkType, BrIssueInfo, RecoveryLink, SourceBatch, PoolTransfer, AuditSheet, ReversalRequest; `rulebook.py` = who approves every BR paper, `services_limits.py` = the one limit check, `services_memo.py` = memo numbers and their register
  br_transfer/   TransferRequest(+Line), TransferOrderInfo, InspectionReport
  br_purchase/   PurchaseRequisition(+Line), SupplyReceiptLink
  br_reports/    templates/ (challan, gate pass, bre1730), generators, MonthlyReturn, report catalogue registrations, schedules
  br_dash/       selectors (kpis by scope), snapshot job, dashboard API per type
  br_map/        Station, RailLine, TrackSegment, Jurisdiction, Place (attachments via core files), `import_osm` and `import_demo_map` commands
  (every app: tests/, fixtures/, urls.py, apps.py registering hooks)
backend/config/settings/br.py   BR apps and settings, included by base.py (env-driven)
frontend/src/
  features/br-login (login, first login, forgotten password), br-org, br-comms, br-items, br-store, br-transfer, br-purchase, br-reports, br-dash, br-map, br-help, br-mobile
  theme/br/      tokens.ts (from docs/mockup/README.md), antd theme; the font comes from @fontsource-variable/noto-sans-bengali
  components/ui/ shared parts of the mockup, charts, DateField, Qty; all on the page /dev/ui (features/br-dev)
  routes/        router.tsx (public pages, sign-in, the shell), pageRoutes.tsx (every page of a signed-in person, with its permission)
  layouts/br/    BrShell (blue bar), MenuRow (words from menu.ts), PersonMenu (text size, language, sign out), MobileShell (the frame of /m)
  api/br*.ts     typed clients
  i18n/{bn,en}/br-*.json
deploy/br/       br.mk (make targets seed-br, seed-br-reset, mail-test, test-own), nginx snippet for /maps, maps/fetch.sh
deploy/e2e/      settings and the helper service of the browser-test stack
scripts/         status.py (plan and status), e2e.sh (gate 2)
docs/            this documentation set; docs/data/ seed data
```

## Modules
| Module | Backend app | Frontend feature | Depends on | Spec |
|---|---|---|---|---|
| Organisation | `br_org` | `br-org` | core orgs/rbac/accounts/warehouses | `modules/br_org.md` |
| Comms & OTP | `br_comms` | `br-comms` | core notifications, br_org | `modules/br_comms.md` |
| Items | `br_items` | `br-items` | core masterdata/inventory, br_org | `modules/br_items.md` |
| Web shell and shared parts | none | `layouts/br`, `components/ui`, `br-dev` | all features | `modules/web-shell.md` |
| Login | `br_login` | `br-login` | core accounts and audit, br_org, br_comms | `modules/login.md` |
| Store work | `br_store` | `br-store` | core inventory/workflow, br_items, br_comms | `modules/br_store.md` |
| Transfers | `br_transfer` | `br-transfer` | br_store | `modules/br_transfer.md` |
| Purchase | `br_purchase` | `br-purchase` | br_store | `modules/br_purchase.md` |
| Reports | `br_reports` | `br-reports` | all above | `modules/br_reports.md` |
| Dashboards | `br_dash` | `br-dash` | br_reports selectors | `modules/br_dash.md` |
| Rail map | `br_map` | `br-map` | br_org | `modules/br_map.md` |
| Mobile | (uses APIs above) | `br-mobile` | br_store, br_comms | `modules/br_mobile.md` |

## Request flow
`React page → api/br<Module>.ts → DRF view (thin, scope-checked) → br_<module>/services.py → core services (posting, approvals, notifications) → models`

## Parts of the old base that are left
The project began on another product. Step 11.2 removed what no BR page, service or test used. This is what is still there and why:

| Part | State |
|---|---|
| `apps/identification`, `apps/analytics` | **Tables only** (`models.py` and migrations). Labels, scan sessions, base dashboards, reports, snapshots and search had no BR user. The apps stay because migrations are never deleted |
| Custody tables in `apps/workflow` (`CustodyRecord`, `CustodyEvent`, `CustodyWriteOff`) | **Tables only**, for the same reason |
| `apps/workflow` entitlements | Kept for the base requisitions. BR's limits have a table of their own (`PostLimit`, 13.2), because an entitlement knows neither a post nor a store |
| `apps/imports` | Kept: the item master page uses it (`/admin/imports`) |
| Base API under `/api/v1/` (items, warehouses, stock documents, transfers, requisitions, approvals, users, roles, offices…) | Kept: BR services call the services behind it, and its tests guard the posting rules. The web app calls only a few of these routes. Each checks its own permission |
| `seed_demo` and the `seed.py` files of the base apps | Kept for the base tests. BR's demo data is `seed_br_demo` only |
| Base pages in `frontend/src/features/` | Six areas are left: audit log, master settings, number series, e-mail settings, imports, messages and own sessions. The others are removed |

## Extension points
- New office levels or departments (Mechanical, Electrical): data only (`OfficeLevel` + role templates).
- Another SMS gateway or push service: one class in `br_comms/adapters/sms/` or `adapters/push/`, its name in `PROVIDERS`, then set `SMS_PROVIDER` or `PUSH_PROVIDER`.
- HRM/SSO: replace `Employee` creation with a sync adapter; keep the model.
- Flutter app (phase 18): the API under `/api/v1/`, with a client made from `docs/openapi.yaml`.
- Splitting a module into a service: modules talk only through services, so the boundary already exists.

## Cross-cutting
- **Scope:** `br_org.selectors.office_qs(user)` everywhere. Tests in every app check cross-office denial.
- **Audit:** core audit log on every change (settings changes included).
- **Settings:** core settings registry, keys `br.*` (listed in each module doc). How they are read, changed and kept: `docs/modules/settings.md`.
- **Numbers:** core number series; the memo numbers of the stores are in `br_store/services_memo.py` (`modules/memo_numbers.md`); BR series keys `br.challan` (moves between categories only), `br.req`, `br.tr`, `br.pr`, `br.ret`, `br.dmg`, `br.audit`.

## Tests and gates
| Gate | Command | What runs |
|---|---|---|
| 1 | `make ci` | status check, lint, types, import rules, backend and frontend tests, missing migrations, production build |
| 2 | `make e2e` | `frontend/e2e/br-*.spec.ts` on the stack `br-pway-e2e` (`docker-compose.e2e.yml`), seeded with `seed_br_demo --profile e2e` |

Who plays the demo story, and how large it is, is in `backend/apps/br_org/demo_cast.py`. Backend tests copy a migrated template database (`backend/core/common/testing_db.py`).

## First build
The documents of phases 0 to 10 are in `docs/archive/v1/`. They are history; never take a rule from them. `OPEN-NOTES.md` there says what became of each open note.
