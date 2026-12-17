# Module: Audit, sessions and attachments

Backend app: `backend/core/audit/, backend/core/files/` · Frontend: `frontend/src/features/audit/ (+ components/AttachmentList)` · Built in: 2.1 · Status: see TODO.md

## Purpose
Traceability: an append-only audit log of business actions, login history pulled from Keycloak events, active API sessions with force logout, and secure file attachments for any record.

## Users and permissions
| Role / permission | Can |
|---|---|
| `audit.log.view` | read audit log (scope-filtered by object) |
| `audit.login.view` | read the login history of the members their scope reaches |
| `users.session.force_logout` | see open sessions and end them |
| `files.attachment.view` | see and download attachments of records they can see |
| `files.attachment.upload` | attach files to records they can see |
| every user | own login history and sessions |

## Entities
AuditLog (actor, action, object type/id/repr, changes before/after with secrets masked, IP, user agent, request id; append-only), LoginEvent (Keycloak event id unique, type, IP, browser, OS, device, optional offline geo), ApiSession (Keycloak `sid`, started, last seen, ended reason), Attachment (owner type/id, file, sha256, size, content type).
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. Audit rows can never be updated or deleted (Postgres trigger `prevent_mutation()`).
2. Services write audit entries for master data, settings, roles/assignments, postings, approvals, exports and logins — not raw model signals.
3. Force logout ends the Keycloak session(s) and puts the `sid` on a Redis deny list until the token expires.
4. Downloads only through 5-minute signed URLs after a scope check on the owner object; other organizations get 404.
5. Allowed file types and maximum size are settings; content type is sniffed, not trusted.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Audit log viewer (filters, before/after diff) | /admin/audit | list pattern | `/audit-logs/` |
| Login history | /me/logins, /admin/logins | list pattern | `/login-events/` |
| Active sessions + Force logout | /me/sessions, /admin/sessions | list pattern | `/sessions/` |
| Attachments tab (every document) | detail pages | theme.html#item tabs | `/attachments/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| KeycloakEventsAdapter | fetch login/admin events since a cursor | fake events in tests | Keycloak Admin API |
| FileStorage | save/open/sign | local volume | S3/MinIO (optional) |

## As built (2.1, backend; screens in 2.4)
- **Writing entries:** services call `core.audit.services.record(actor, action, obj, changes)` inside their own transaction, so the entry and the change commit or roll back together. `snapshot()` + `diff()` build `changes`; keys that look like secrets are masked at any depth. IP and user agent come from the request context (`AuditContextMiddleware`), the request id from `X-Request-Id`.
- **Audited now:** organizations, org units, cost centres, fiscal years, memberships; users (create, update, deactivate, reactivate, reset e-mail, just-in-time provisioning), employees, preferences; roles and role assignments; force logout; attachment uploads and issued download links. Postings are audited from 5.2.
- **Login history:** `audit.sync_login_events` runs every 5 minutes, re-reads the last 15 minutes and dedups on the Keycloak event id. Keycloak's stored events have no User-Agent; it is filled from the `ApiSession` with the same `sid` once that session has called the API. Country and city need a GeoLite2 file at `GEOIP_DB_PATH`.
- **Sessions:** a row per Keycloak `sid`, created by the first API call of the session. Force logout writes a deny entry to Redis first (per `sid`; for "all sessions" also "tokens issued until now"), then calls Keycloak. An ended row is refused even if Redis was flushed.
- **Who sees whose sessions and sign-ins:** members of the active organization within the caller's unit scope, minus super admins and minus people with a membership in another organization (those are for a super admin).
- **Attachments:** owner types are registered in `core/files/owners.py`; a new module registers its documents there. Allowed: PDF, PNG, JPEG, WebP, DOCX, XLSX (no macros), CSV, TXT, up to 10 MB (Django settings until 2.2). Bytes are behind the `file_storage` adapter (`local` under `backend/var/attachments`, `mock` in tests).

## Open points
- Organization logo: a logo can be uploaded as an attachment of the organization; wiring it to `logo_path` and the shell is for 2.4.
- Virus scanning: 14.2. S3/MinIO storage: 14.3.
