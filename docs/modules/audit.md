# Module: Audit, sessions and attachments

Backend app: `backend/core/audit/, backend/core/files/` · Frontend: `frontend/src/features/audit/ (+ components/AttachmentList)` · Built in: 2.1 · Status: see TODO.md

## Purpose
Traceability: an append-only audit log of business actions, login history pulled from Keycloak events, active API sessions with force logout, and secure file attachments for any record.

## Users and permissions
| Role / permission | Can |
|---|---|
| `audit.log.view` | read audit log (scope-filtered by object) |
| `audit.login.view` | read everyone's login history |
| `users.session.force_logout` | end sessions |
| `files.attachment.upload` | attach files |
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

## Open points
- none
