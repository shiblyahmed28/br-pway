# API: BR P-Way MMS (BR endpoints)

Base URL: `/api/v1/` (core) · BR endpoints under `/api/v1/br/` · Auth: Keycloak bearer token + BR OTP gate (D-BR-006) · JSON · core pagination, error envelope and idempotency key are inherited (see `docs/upstream/SI-API.md`).
Every list endpoint is filtered by the caller's office scope. Fetching an object outside the scope returns **404, not 403**, so it does not reveal that the object exists.

The table is the **planned** index. Each prompt fills in the request and response details of the endpoints it builds, and the "Used by" column.

| Method | Path | Purpose | Permission | Prompt | Used by |
|---|---|---|---|---|---|
| GET | /br/config/ | UI config: `{demo_mode, default_lang, logo_url}`. No office data | any signed-in user | 0.2 | `BrShell`, `DemoBar` |
| GET | /br/offices/tree/ | Office tree for the organogram (levels, status, roles count) | `br.org.view` | 1.3 | |
| POST/PATCH | /br/offices/ · /br/offices/{key}/ | Create / edit / deactivate office | `br.org.manage` | 1.3 | |
| GET/POST/PATCH | /br/offices/{key}/roles/ | Office roles, assign users, scope | `br.roles.manage` | 1.3 | |
| GET | /br/me/scope/ | Offices the caller can see + dashboard type | any | 1.3 | |
| CRUD | /br/employees/ · /br/designations/ · /br/sections/ · /br/gangs/ | Mini HRM | `br.hrm.manage` | 1.4 | |
| POST | /br/users/ | Create login for employee, send set-password link | `br.hrm.manage` | 1.4 | |
| POST | /br/otp/send/ · /br/otp/verify/ | OTP for login gate and other purposes | authenticated / public for set-password | 2.2 | |
| GET/PUT | /br/notify/matrix/ · /br/notify/templates/ | Notification matrix & templates | `br.notify.manage` | 2.3 | |
| GET | /br/notify/deliveries/ · POST …/{id}/resend/ | Delivery log | `br.notify.log` | 2.3 | |
| GET | /br/notify/inbox/ · POST …/read/ | In-app bell | any | 2.3 | |
| GET | /br/dev/sms-outbox/ | Mock SMS outbox (dev/demo only) | `br.notify.log` | 2.1 | |
| CRUD | /br/items/{id}/profile/ · /br/items/{id}/office-settings/ · /br/reorder-levels/ | BR item attributes | `br.items.manage` | 3.1 | |
| POST/GET | /br/item-cleanup/ … | Clean-up batches and decisions | `br.items.manage` | 3.2 | |
| GET/PUT/POST | /br/opening/{office}/ (+ /lines/, /submit/, /approve/, /template.xlsx, /import/) | Opening stock | `br.opening.*` | 3.4 | |
| GET/PUT | /br/store-settings/ (+ /enforcement/, /limits/, /work-types/) | Store settings | `br.settings.manage` | 4.1 | |
| POST | /br/direct-out/ (+ /{id}/submit/, /{id}/otp/, /{id}/confirm/) | Direct stock out wizard | `br.store.issue` | 4.2 | |
| POST | /br/stock-in/ | Stock in variants | `br.store.receive` | 4.4 | |
| GET/POST | /br/requisitions/ (+ approve, send-back, forward, reject, issue, collect) | Requisition flow | `br.req.*` | 4.5 | |
| POST | /br/returns/ · /br/recovered/ · /br/damage/ · /br/pool-transfer/ | Return, recovered, damage, pool move | `br.store.*` | 4.5–4.6 | |
| CRUD | /br/audits/ | Physical audit | `br.audit.*` | 4.7 | |
| GET | /br/stock/ | Current stock (6 states, pool, grade, scope) | `br.stock.view` | 4.8 | |
| GET | /br/approvals/inbox/ | My approvals across BR documents | any approver | 4.8 | |
| GET/POST | /br/transfer-requests/ · /br/availability/?item=&grade=&qty= · /br/transfer-orders/ (+ dispatch, receive, inspection) | Store-to-store | `br.transfer.*` | 5.1 | |
| GET/POST | /br/purchase-requisitions/ (+ submit, approve…) | Purchase requisition | `br.pr.*` | 5.3 | |
| GET | /br/docs/{type}/{id}/challan.pdf · gate-pass.pdf | Printed forms | doc visible | 6.1 | |
| GET/POST | /br/monthly-returns/ (+ generate, check, submit, reopen-request, approve-reopen, pdf, xlsx) | Monthly return | `br.return.*` | 6.2–6.3 | |
| GET | /br/reports/catalogue/ · /br/reports/{code}/?format=pdf\|xlsx\|docx | Report catalogue | `br.reports.view` | 6.4–6.5 | |
| CRUD | /br/report-schedules/ | Scheduled reports | `br.reports.schedule` | 6.6 | |
| GET | /br/dashboard/{type}/?offices= | Dashboard data | dashboard type of role | 7.1 | |
| GET | /br/map/layers/{lines\|segments\|stations\|offices\|places}.geojson | Map layers (scope applied to office popups) | `br.map.view` | 8.1 | |
| GET/PATCH | /br/map/{kind}/{id}/ (+ attachments) | Feature details / edit | `br.map.view` / `br.map.edit` | 8.1, 8.4 | |
| GET/POST | /br/m/… | Mobile-optimised endpoints (requester home, my requests, quick approve) | requester / SSAE / officer | 9.x | |
