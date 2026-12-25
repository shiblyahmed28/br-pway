# Structure and architecture: BR P-Way MMS

## How BR sits on Smart Inventory
```mermaid
flowchart TB
  subgraph SI[Smart Inventory core — do not edit here]
    C1[core: orgs, org units, accounts, rbac + scope, audit, settings registry, notifications, files]
    C2[apps: masterdata, warehouses, inventory ledger + posting, identification, analytics, workflow approvals + requisitions]
  end
  subgraph BR[BR edition — this repo adds]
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
BR apps call core **services and selectors**, register **hooks** (settings, permissions, events, approver resolvers, report templates, menu items) and add **one-to-one profile models**. They never change core tables or code. Core changes go through `docs/change-requests/UPSTREAM-NNN.md`.

## Runtime
```mermaid
flowchart LR
  U[Browser / phone PWA] --> N[Nginx]
  N --> F[React build: core + br features]
  N --> A[Django + DRF API]
  N --> K[Keycloak]
  N --> T[/maps/bangladesh.pmtiles static, range requests/]
  A --> D[(PostgreSQL)]
  A --> R[(Redis)] --> W[Celery worker + beat: OTP, notifications, monthly return, reports]
  A --> X[Adapters: EmailAdapter Mailpit/Gmail, SmsAdapter mock/stubs, MapImport]
```
Login: Keycloak (password) → the API checks the **BR OTP gate** (D-BR-006) → scoped data. Files (attachments, generated PDFs) use core `files` (volume, signed URLs).

## Folder map (BR parts only; core folders as in `docs/upstream/SI-STRUCTURE.md`)
```
backend/apps/
  br_org/        models (OfficeLevel, Office, OfficeRoleTemplate, BrRoleProfile, Designation, Employee, Section, Gang)
                 services.py (create_office, sync_org_unit, create_office_roles, assign_user, scope helpers)
                 selectors.py (user_offices(user), office_qs(user), assert_office_access)
                 management/commands/ (seed_br_org, import_employees)
  br_comms/      adapters/email.py, adapters/sms/{base,mock,cloudxino,bulksmsbd,mimsms,sendmysms}.py
                 otp.py (OtpService) · middleware.py (OtpGate) · notify/ (catalogue, matrix, render, dispatch, log)
  br_items/      BrItemProfile, ItemOfficeSetting, ReorderLevel, CleanupBatch/Row, OpeningSession/Line
  br_store/      StoreSettings helpers, IssueLimit, WorkType, BrIssueInfo, RecoveryLink, SourceBatch, PoolTransfer, AuditSheet
  br_transfer/   TransferRequest(+Line), TransferOrderInfo, InspectionReport
  br_purchase/   PurchaseRequisition(+Line), SupplyReceiptLink
  br_reports/    templates/ (challan, gate pass, bre1730), generators, MonthlyReturn, report catalogue registrations, schedules
  br_dash/       selectors (kpis by scope), snapshot job, dashboard API per type
  br_map/        Station, RailLine, TrackSegment, Jurisdiction, Place (attachments via core files), `import_osm` and `import_demo_map` commands
  (every app: tests/, fixtures/, urls.py, apps.py registering hooks)
backend/config/settings/br.py   BR defaults included by base settings (env-driven)
frontend/src/
  features/br-org, br-comms, br-items, br-store, br-transfer, br-purchase, br-reports, br-dash, br-map, br-help, br-mobile
  theme/br/      tokens.ts (from docs/mockup/README.md), antd theme, fonts (Hind Siliguri, bundled)
  layouts/br/    BrShell (gov strip, header, sidebar from menu registry), MobileShell
  api/br*.ts     typed clients
  i18n/{bn,en}/br-*.json
deploy/br/       br.mk (make targets seed-br, seed-br-reset, sync-upstream-docs), nginx snippet for /maps, maps/fetch.sh, keycloak realm notes
docs/            this documentation set; docs/data/ seed data; docs/upstream/ copied SI docs
```

## Modules
| Module | Backend app | Frontend feature | Depends on | Spec |
|---|---|---|---|---|
| Organisation | `br_org` | `br-org` | core orgs/rbac/accounts/warehouses | `modules/br_org.md` |
| Comms & OTP | `br_comms` | `br-comms` | core notifications, br_org | `modules/br_comms.md` |
| Items | `br_items` | `br-items` | core masterdata/inventory, br_org | `modules/br_items.md` |
| Store work | `br_store` | `br-store` | core inventory/workflow, br_items, br_comms | `modules/br_store.md` |
| Transfers | `br_transfer` | `br-transfer` | br_store | `modules/br_transfer.md` |
| Purchase | `br_purchase` | `br-purchase` | br_store | `modules/br_purchase.md` |
| Reports | `br_reports` | `br-reports` | all above, core analytics | `modules/br_reports.md` |
| Dashboards | `br_dash` | `br-dash` | br_reports selectors | `modules/br_dash.md` |
| Rail map | `br_map` | `br-map` | br_org | `modules/br_map.md` |
| Mobile | (uses APIs above) | `br-mobile` | br_store, br_comms | `modules/br_mobile.md` |

## Request flow
`React page → api/br<Module>.ts → DRF view (thin, scope-checked) → br_<module>/services.py → core services (posting, approvals, notifications) → models`

## Extension points
- New office levels or departments (Mechanical, Electrical): data only (`OfficeLevel` + role templates).
- Real SMS gateway: implement one class in `br_comms/adapters/sms/`, then set `SMS_PROVIDER`.
- HRM/SSO: replace `Employee` creation with a sync adapter; keep the model.
- Native mobile app: the same `/api/br/m/` endpoints.
- AI forecasting: core phase 15 (upstream) reads the same ledger.
- Splitting a module into a service: modules talk only through services, so the boundary already exists.

## Cross-cutting
- **Scope:** `br_org.selectors.office_qs(user)` everywhere. Tests in every app check cross-office denial.
- **Audit:** core audit log on every change (settings changes included).
- **Settings:** core settings registry, keys `br.*` (listed in each module doc).
- **Numbers:** core number series; BR series keys `br.challan`, `br.req`, `br.tr`, `br.pr`, `br.ret`, `br.dmg`, `br.audit`.
