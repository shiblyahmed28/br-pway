# API: Smart Inventory

Base URL: `/api/v1/` · Auth: Keycloak bearer token (OIDC PKCE in the SPA; client-credentials for integrations) · Format: JSON · Interactive docs: `/api/docs/` (dev)

The React app and every external client use the same REST API (CONCEPT §94 API-first). The OpenAPI schema
(drf-spectacular) at `/api/schema/` is generated and committed as `docs/openapi.yaml` at each phase close; the
frontend generates its TypeScript types from it.

## 1. Conventions

| Topic | Rule |
|---|---|
| Base path | `/api/v1/`. Breaking changes → `/api/v2/` (never break v1 silently). |
| Auth | `Authorization: Bearer <Keycloak access token>`. Service accounts (sub-phase 13.1) use client-credentials tokens. |
| Organization | `X-Organization-Id: <uuid>` header (set by the org switcher). Must be a membership of the caller, else 403. |
| Language | `Accept-Language: bn` / `en` for messages and `name` fallback fields. |
| IDs | UUID in paths. Business numbers are filters (`?number=REQ-2026-000001`). |
| Naming | Plural kebab-case resources: `/items/`, `/stock-transfers/`. JSON fields snake_case. |
| Decimals | Quantities and money are **strings** in JSON (`"12.500000"`) to avoid float loss. |
| Dates | ISO 8601 with offset; server returns UTC (`Z`); client renders Asia/Dhaka. |
| Pagination | Cursor pagination for ledgers/audit/history; page-number (max 200) for masters. `{"results": [...], "next": ..., "previous": ..., "count": n|null}` |
| Filtering | `?field=`, `?field__in=a,b`, `?search=`, `?ordering=-created_at`. Only whitelisted fields. |
| Idempotency | All POSTs that post stock, approve, issue, receive, or create documents require `Idempotency-Key` (UUID). Replay → same response; same key, different body → 409 `idempotency_conflict`. |
| Concurrency | Editable documents return `ETag: "<version>"`; PATCH/PUT/actions require `If-Match`; mismatch → 412. |
| Actions | State changes are explicit action endpoints: `POST /requisitions/{id}/submit/`, `/approve/`, `/reject/`, `/cancel/`. Never PATCH a `status` field. |
| Soft delete | `DELETE` on master data = deactivate (returns 200 with the object). `POST /{id}/reactivate/`. Ledger/document deletes do not exist. |
| Secrets | Secret fields are write-only (`password`, `api_key`) and come back as `"********"` or `has_password: true`. |
| Files | Upload `multipart/form-data` to `/attachments/`; download via `GET /attachments/{id}/download-url/` → short-lived signed URL. |
| Exports | `POST /reports/{code}/run/` with `format` = json/pdf/xlsx/csv; small → 200 file stream; large → 202 + execution id; poll `/report-executions/{id}/`. |
| Rate limits | DRF throttles: login-adjacent and export endpoints stricter; 429 with `Retry-After`. |

**Authentication (0.3):** `Authorization: Bearer <Keycloak access token>`; RS256 only; signature via the realm JWKS (cached 10 min, refetched on an unknown `kid`); `iss` must equal `KEYCLOAK_PUBLIC_URL/realms/smart-inventory`, `aud` must contain `si-api`, `exp`/`nbf` with 30 s skew. Any failure, a deactivated user, or a username owned by another identity is `401 not_authenticated` with `WWW-Authenticate: Bearer`. Keycloak unreachable is `503 service_unavailable` (never 401, so users are not logged out by an outage). The first valid token creates the local user (one row per `sub`, even under concurrency). Timestamps leave the API in UTC (`UTCDateTimeField`).

**Implemented in 0.2 (`core/common/api`):** default permission is deny-all (a view must declare its own permission classes); page pagination `{count,next,previous,results}` with `page_size` capped at 200 and cursor pagination with `count: null`; filtering only on a view's `filter_fields` (`?field=`, `?field__in=a,b`; anything else is ignored) plus `?search=` and `?ordering=`; `QuantityField` / `MoneyField` render decimals as 6-place strings; `@idempotent` on POST actions (header must be a UUID, replay sends `Idempotent-Replayed: true`, a failed request releases the key); every response carries `X-Request-Id`. Swagger UI (`/api/docs/`) and `/api/schema/` exist only when `API_DOCS_ENABLED` (dev/test).

## 2. Error envelope

```json
{
  "error": {
    "code": "insufficient_stock",
    "message": "Only 4.000000 PCS available in WH-A / A-03-R2.",
    "message_en": "Only 4.000000 PCS available in WH-A / A-03-R2.",
    "message_bn": "WH-A / A-03-R2-এ মাত্র ৪ পিস আছে।",
    "details": [{"field": "lines[2].qty", "code": "max_value", "message": "..."}],
    "request_id": "01JF…"
  }
}
```

`message` is in the request language (`Accept-Language`); `message_en` and `message_bn` are always present. `details[].field` uses `lines[2].qty` paths. Unhandled exceptions return the generic `server_error` envelope (no traceback). Unknown `/api/` URLs return a `not_found` envelope when `DEBUG` is off.

Standard codes: `validation_error` (400, also `idempotency_key_required`), `service_unavailable` (503), `not_authenticated` (401), `permission_denied` (403), `not_found` (404 —
also used for **out-of-scope** objects so scope is not leaked), `conflict` / `idempotency_conflict` /
`invalid_state` (409), `precondition_failed` (412), `insufficient_stock` / `reservation_exceeds_on_hand` /
`negative_stock_not_allowed` / `item_locked` (422), `rate_limited` (429), `server_error` (500).

## 3. Permission check order (every endpoint)

1. Authenticated and active user (or service account) → else 401.
2. Organization header is a membership → else 403.
3. Permission code granted in **some** scope → else 403.
4. Object/warehouse within the scope for that permission → else 404.
5. Validation → 400/422. Business state → 409.

## 4. Endpoint index (grows per sub-phase — the agent replaces each row with the real endpoints and permission codes when built)

| Area | Endpoints | Sub-phase | Used by (frontend) |
|---|---|---|---|
| Health | **built in 0.2:** `GET /api/health/live` (always 200), `GET /api/health/ready` (database + redis + keycloak JWKS; 503 and `checks` when one fails). Unversioned, no authentication. | 0.2 | nginx / monitoring |
| Me | **built in 0.3, organizations in 1.1:** `GET /api/v1/me/` (id, username, email, display_name, is_active, is_super_admin, last_login_at in UTC, `profile` `{designation, phone, photo_path, org_unit}`, `preferences` (see `/me/preferences/`), `permissions` (the user's effective permissions in `permissions_organization` = the header organization or the default one: `[{code, name_en, name_bn, is_sensitive, everything, org_unit_ids, warehouse_ids}]`, empty without an organization context; a super admin holds every registered code), `organizations`: `[{id, code, name_en, name_bn, brand_color, is_default}]` from 1.1 (memberships; all active organizations for a super admin), `permissions` as described above, built in 1.4). Permission: authentication only (`IsAuthenticatedUser`); 401 without a valid token. | 0.3/1.2 | `layouts/AppShell`, `auth/` (0.4) |
| Organizations (**built in 1.1, permissions enforced in 1.4**) | Base `/api/v1/`. **Permission per endpoint (1.4):** `/organizations/`: any signed-in user reads the organizations they belong to (no organization header needed); `POST` needs a **super admin** (no organization exists yet to hold the permission in); `PATCH` needs `orgs.organization.manage` **in that organization**; `DELETE`/`reactivate` need a **super admin** (D-038) (another organization's object → 404). The organization-scoped rows below need `X-Organization-Id` (or the default membership; not a member → 403 `organization_forbidden`; malformed → 400): reading org units, cost centres and fiscal years needs membership only (the structure feeds pickers); writing needs `orgs.unit.manage` (units, cost centres; **inside the caller's unit scope**) or `orgs.organization.manage` (fiscal years); 403 `shared_user` = the person also belongs to another organization (super admin only: PATCH/deactivate/reactivate/reset-password on `/users/`, adding/reactivating/deactivating memberships, default organization); 403 `cannot_grant` = the person holds more than you could grant; roles: 403 `cannot_grant`/`self_assignment` for role create/edit/deactivate beyond your reach or on a role you hold; `/role-assignments/` is limited to the people in your unit scope. Memberships read `users.user.view`, write `users.user.edit` (inside the caller's unit scope; adding a person who belongs to another organization or choosing their default organization is super admin only, D-038). Missing permission → 403 `permission_denied`; outside scope → 404. Masters are deactivated: `DELETE` returns 200 with the object, `POST …/reactivate/` undoes it. | | |
| | `GET/POST /organizations/`, `GET/PATCH/DELETE /organizations/{id}/`, `POST /organizations/{id}/reactivate/` — filters `code`, `is_active`; search `code`, `name_*`. Members see their active organizations, a super admin all. `code` is fixed after creation; brand colour must reach 4.5:1 on white (400 `low_contrast`). | 1.1 | `features/organizations` profile & branding (1.5) |
| | `GET/POST /org-units/`, `GET/PATCH/DELETE /org-units/{id}/`, `POST /org-units/{id}/move/` `{"parent": uuid\|null}` (400 `cycle` under itself or a descendant), `POST …/reactivate/`, `GET /org-units/tree/` (nested `children`, `?include_inactive=1`). Filters `code`, `type`, `parent`, `is_active`. A unit with active children cannot be deactivated (409). | 1.1 | org unit tree (1.5) |
| | `GET/POST /cost-centres/`, `GET/PATCH/DELETE /cost-centres/{id}/`, `POST …/reactivate/`. Filters `code`, `org_unit`, `is_active`. | 1.1 | settings screens (1.5) |
| | `GET/POST /fiscal-years/`, `GET /fiscal-years/{id}/` (no delete; overlap → 409, end before start → 400). | 1.1 | settings screens (1.5) |
| | `GET/POST /memberships/`, `GET/PATCH/DELETE /memberships/{id}/`, `POST …/reactivate/`: members of the active organization; the first membership of a user is their default, `PATCH {"is_default": true}` moves the default (only one per user). | 1.1 | org switcher (1.5), users (1.2) |
| Organizations | `/organizations/`, `/org-units/`, `/cost-centres/`, `/fiscal-years/`, `/memberships/` | 1.1 | `features/organizations` |
| Users (**built in 1.2, permissions enforced in 1.4**) | Needs `X-Organization-Id` like all organization data. **Codes:** `GET /users/`, `GET /users/{id}/`, `GET /users/{id}/effective-access/` `users.user.view`; `POST /users/` `users.user.create`; `PATCH /users/{id}/` `users.user.edit`; `POST …/deactivate/` and `…/reactivate/` `users.user.deactivate`; `POST …/reset-password/` `users.user.reset_password`; employees: read `users.employee.view`, write `users.employee.manage`. A user is "in" the organization unit of their profile: a holder with a unit scope sees and changes only users in that unit and below (others → 404; a unit outside the scope in the body → 400). A user is reachable only through an active membership of the active organization (others → 404). No `DELETE`: users are deactivated. Keycloak owns passwords: no endpoint accepts, returns or logs one. | | |
| | `GET/POST /users/`, `GET/PATCH /users/{id}/`; filters `username`, `email`, `is_active`, `role` (a role id: users holding it; another organization's role matches nobody); search `username`, `email`, `display_name`. `POST` body `{username, email, display_name, designation?, phone?, org_unit?, employee?, send_invite?}` creates the Keycloak user first, then the local rows and the membership; the answer has `invite_sent` (false: the account exists but the e-mail failed). `username` never changes. Errors: 409 `identity_conflict` (Keycloak already has it), 503 (Keycloak unreachable, nothing created). | 1.2 | users (1.5) |
| | `POST /users/{id}/deactivate/` (Keycloak disable + end sessions; 409 `cannot_deactivate_self`), `POST …/reactivate/`, `POST …/reset-password/` (204, Keycloak e-mails an UPDATE_PASSWORD link; 409 for a deactivated user). Super-admin accounts: only a super admin may change them. | 1.2 | users (1.5) |
| | `GET/POST /employees/`, `GET/PATCH/DELETE /employees/{id}/` (DELETE deactivates, 200), `POST …/reactivate/`; filters `employee_no`, `org_unit`, `user`, `is_active`; search `employee_no`, `name_*`, `email`, `phone`. `employee_no` is fixed after creation; one employee per user per organization. | 1.2 | employees (1.5) |
| | `GET/PATCH /me/preferences/`: the caller's own `{language: en\|bn, theme: classic\|light\|dark\|green, primary_color, background_color, text_color (#RRGGBB or "", text on background needs 4.5:1), density: comfortable\|compact, saved_filters: object, dashboard_layout_id}`. Authentication only. Reading saves nothing. | 1.2 | /me, header user menu |
| | `POST /users/{id}/force-logout/` (204; see Audit below). | 2.1 | users, sessions (2.4) |
| RBAC (**built in 1.4** on the 1.3 engine) | Needs `X-Organization-Id`. **`GET /permissions/`** (the registered codes with bn/en names and `is_sensitive`; `rbac.role.view`). **`/roles/`** `GET`/`POST` (`rbac.role.view` / `rbac.role.create`), **`/roles/{id}/`** `GET` / `PATCH` / `DELETE` = deactivate (`rbac.role.view` / `rbac.role.edit`), `POST …/reactivate/` (`rbac.role.edit`); `code` is fixed; body `permissions: [codes]`, `default_scope_type` (NONE/ORGANIZATION/ORG_UNIT/WAREHOUSES), `default_org_unit`. **`GET/PUT /roles/{id}/permissions/`** (`{"permissions": [codes]}`; read `rbac.role.view`, replace `rbac.role.edit`; marks the role customized). A non-super-admin cannot put a permission into a role that they do not hold (403 `cannot_grant`). **`/role-assignments/`** `GET` (`rbac.role.view`; filters `user`, `role`, `scope_mode`, `is_active`) / `POST` `{user, role, scope_mode?, org_unit?, valid_from?, valid_to?, reason?}` (`rbac.assignment.manage`), **`/role-assignments/{id}/`** `GET` / `PATCH` / `DELETE` = revoke (`rbac.assignment.manage`). Errors: 403 `self_assignment` (nobody changes their own assignments), 403 `cannot_grant` (a permission or scope the granter does not hold), 409 same assignment twice, 400 invalid input. **`GET /users/{id}/effective-access/`** (`users.user.view`): `{user, organization, is_super_admin, assignments[], permissions[]}` with each permission's scope `{everything, org_unit_ids, warehouse_ids}`. | 1.4 | `features/rbac` |
| Audit (**built in 2.1**) | Cursor paginated, newest first. **`GET /audit-logs/`, `GET /audit-logs/{id}/`** `audit.log.view`: entries of the active organization; a unit-scoped reader sees the entries whose object is in their units; filters `action`, `object_type`, `object_id`, `actor`. Read only. | 2.1 | audit viewer `/admin/audit` (2.4) |
| | **`GET /login-events/`** `audit.login.view`: sign-ins, failures, sign-outs of the members the caller's scope reaches; filters `user`, `event_type`. Super admins and people who also belong to another organization are visible to a super admin only. **`GET /me/login-events/`**: the caller's own, authentication only. | 2.1 | `/admin/logins`, `/me/logins` (2.4) |
| | **`GET /sessions/`** (open sessions, filter `user`), **`POST /sessions/{id}/force-logout/`**, **`POST /users/{id}/force-logout/`** (every session of the person): `users.session.force_logout`, unit-scoped, same guards as editing the person (403 `shared_user`, 403 `cannot_grant`, super admin only for a super admin). 204. The token is refused (401) from the next request on; **503** means access here is ended but Keycloak could not be told: repeat the call. **`GET /me/sessions/`**, **`POST /me/sessions/{id}/end/`**: the caller's own, authentication only. | 2.1 | `/admin/sessions`, `/me/sessions` (2.4) |
| Files (**built in 2.1**) | **`GET /attachments/?owner_type=&owner_id=`** (both required), **`GET /attachments/{id}/`**, **`GET /attachments/{id}/download-url/`**: `files.attachment.view`. **`POST /attachments/`** (`multipart/form-data`: `owner_type`, `owner_id`, `file`): `files.attachment.upload`. Both codes must reach the owner record's unit, and the owner's own view permission applies (`accounts.employee` → `users.employee.view`); otherwise 404. Owner types now: `organizations.organization`, `organizations.orgunit`, `accounts.employee`. 400 codes: `empty`, `too_large` (10 MB), `type_not_allowed` (type is sniffed from the bytes). `download-url` answers `{url, expires_in: 300}`; **`GET /api/files/download/{token}/`** serves the file without a bearer token while the signature is fresh and the issuer may still see the attachment (else 404). | 2.1 | `components/AttachmentList` (2.4) |
| Settings (**built in 2.2**) | **`GET /settings/`** (every definition as it resolves for the active organization, with `source`: DEFAULT/SYSTEM/ORGANIZATION; not paginated), **`GET /settings/{key}/`**: `settings.config.view`. **`PUT /settings/{key}/`** `{level: ORGANIZATION\|SYSTEM, value}` (`value: null` removes the override): `settings.config.manage` held organization-wide (403 `scope_too_narrow` for a unit scope); `SYSTEM` is super admin only; `WAREHOUSE`/`ITEM` are 400 until 3.2/4.2. A secret comes back as `value: null` with `has_value`. 503 if a secret is sent and the server has no encryption key. Unknown key 404. | 2.2 | Master Settings `/admin/settings` (2.4) |
| | **`GET /feature-flags/`** (every member: menus depend on it), **`PUT /feature-flags/{key}/`** `{level, enabled}` (`enabled: null` removes the override): `settings.config.manage`, same level rules as settings. Endpoints of a module that is off answer 404. | 2.2 | `/admin/settings/modules` (2.4) |
| | **`GET /terminology/`, `GET /terminology/{id}/`** (every member: it is the i18n overlay; not paginated), **`POST`** `{key, text_en?, text_bn?}` (at least one text; 409 if the key is already overridden), **`PATCH /terminology/{id}/`**, **`DELETE`** (deactivates, 204): writes need `settings.config.manage` organization-wide. | 2.2 | `/admin/settings/terminology` (2.4) |
| | **`GET /number-series/`, `GET /number-series/{id}/`** (`settings.config.view`), **`POST`** `{doc_type, prefix, pattern?}` for the current fiscal year (409 if it exists), **`PATCH`** `{prefix?, pattern?}` (`settings.config.manage`, organization-wide). `next_value` is read only. There is no endpoint that takes a number: documents do, in their own transaction. | 2.2 | `/admin/settings/numbering` (2.4, admin polish 13.3) |
| Notifications (**built in 2.3**) | **`GET /notifications/`** (the caller's own in the active organization, newest first), **`GET /notifications/unread-count/`** → `{count}`, **`POST /notifications/{id}/read/`** (somebody else's: 404), **`POST /notifications/read-all/`** (204): every member. | 2.3 | header bell, `/notifications` (2.4) |
| | **`GET /event-types/`**; **`GET/POST /notification-rules/`**, **`GET/PATCH/DELETE /notification-rules/{id}/`** (DELETE switches the rule off), **`POST …/reactivate/`**; **`GET/POST /notification-templates/`**, **`GET/PATCH/DELETE /notification-templates/{id}/`** (an organization's own wording; DELETE restores the default); **`GET /notification-deliveries/`**, **`GET …/{id}/`** (e-mail log without message bodies; filters `event_type`, `status`, `rule`): all `notifications.rule.manage`, held organization-wide (403 `scope_too_narrow` otherwise). Rule `recipients`: `{event_user?, roles?: [codes], warehouse_roles?: [codes], users?: [ids], emails?: [addresses]}`; a private event type accepts `event_user` only. | 2.3 | `/admin/notifications/rules` (2.4) |
| | **`GET/PUT /email-config/`** (the organization's SMTP settings; `password` is write-only, the answer has `has_password`; left out = keep, `""` = remove; changing host, port, security or username needs the password again), **`POST /email-config/test/`** `{to?}` → `{sent, error}` with `error` a short code (`authentication_failed`, `connection_failed`, `timeout`, `tls_failed`, …): `settings.email.manage`, organization-wide. 503 if a password is sent and the server has no encryption key. | 2.3 | `/admin/settings/email` (2.4) |
| Master data | `/uoms/`, `/uom-conversions/`, `/categories/` (tree), `/item-types/`, `/brands/`, `/manufacturers/`, `/items/`, `/custom-fields/`, `/suppliers/`, `/parties/` | 3.1–3.3 | `features/masterdata` |
| Warehouses | `/warehouses/`, `/warehouses/{id}/locations/` (tree), `/locations/`, `/warehouses/{id}/team/`, `/item-warehouse-policies/` | 4.1–4.2 | `features/warehouses` |
| Imports | `/import-jobs/` (upload, dry-run, commit, errors.xlsx), `/import-templates/{entity}/` | 3.5 | `features/imports` |
| Inventory | `/stock/` (enquiry: by item/warehouse/location/lot/status), `/stock/available/`, `/movements/` (ledger), `/items/{id}/bin-card/`, `/transactions/` (+ `post`, `reverse`), `/opening-stock/`, `/stock-in/`, `/stock-out/`, `/returns/`, `/adjustments/`, `/status-changes/`, `/lots/`, `/units/` (+ children), `/reservations/`, `/stock-transfers/` (+ `approve`, `dispatch`, `receive`, `resolve-discrepancy`), `/reorder-events/` | 5.x–6.x | `features/inventory` |
| Identification | `/identifiers/`, `/labels/print/` (PDF/ZPL), `/label-templates/`, `/scan/resolve/` (value → item/lot/unit/location), `/identification-policies/`, `/mass-stock-in/`, `/mass-stock-out/` (scan sessions) | 7.x | `features/identification` |
| Analytics | `/dashboards/`, `/dashboard-widgets/{code}/data/`, `/reports/` (definitions allowed to me), `/reports/{code}/run/`, `/report-executions/`, `/saved-reports/`, `/snapshots/`, `/search/` | 8.x | `features/analytics`, header search |
| Workflow | `/approval-workflows/`, `/approvals/inbox/`, `/approvals/{id}/act/`, `/requisitions/` (+ `submit`, `cancel`, `issue`, `print`), `/entitlements/`, `/collection-slots/`, `/custody/` (+ `return`) | 9.x | `features/workflow` |
| Procurement | `/purchase-requisitions/`, `/purchase-orders/` (+ `approve`, `revise`, `close`), `/goods-receipts/` (+ `inspect`, `post`), `/supplier-returns/` | 10.x | `features/procurement` |
| Outbound | `/dispatch-orders/` (+ `pick`, `pack`, `dispatch`, `deliver`), `/delivery-challans/` | 11.1 | `features/outbound` |
| Ops | `/putaway-rules/`, `/putaway/suggest/`, `/stock-audits/` (+ `start`, `count`, `submit`, `approve`), `/condemnations/`, `/disposals/`, `/gate-passes/` (+ `verify`) | 12.x | `features/warehouse_ops` |
| Integration | `/ext/v1/items/`, `/ext/v1/stock/`, `/external-mappings/`, `/webhooks/`, `/accounting-exports/`, `/print-templates/`, `/industry-profiles/` (+ `apply`), `/sms-config/` | 13.x | `features/integration`, external clients |
| AI | `/ai/forecasts/`, `/ai/suggestions/reorder/`, `/ai/anomalies/`, `/ai/ask/` | 15.x | `features/ai` |
| Hardware | `/devices/`, `/hardware-events/` (ingest, idempotent), `/location-mismatches/` | 16.x | `features/hardware`, devices |

## 5. Versioning and deprecation

Additive changes are fine in v1. Removing/renaming a field: mark deprecated in schema for one minor release,
add to `CHANGELOG.md` "Deprecated", then remove in the next major.
