# Module: Notifications and email

Backend app: `backend/core/notifications/` · Frontend: `frontend/src/features/notifications/` · Built in: 2.3 (SMS channel 13.5) · Status: see TODO.md

## Purpose
Turns domain events into in-app notifications, emails and (later) SMS, according to rules admins configure. Holds the SMTP configuration with a test button.

## Users and permissions
| Role / permission | Can |
|---|---|
| `notifications.rule.manage` | create/edit rules and templates |
| `settings.email.manage` | edit SMTP settings, send test email |
| every user | read own notifications, mark read |

## Entities
EventType (code e.g. `inventory.low_stock`, module, payload schema), NotificationRule (event, channels IN_APP/EMAIL/SMS, recipients: roles-in-scope, users, warehouse roles, explicit emails; throttle), NotificationTemplate (event, channel, language, subject, body), Notification (in-app), NotificationDelivery (channel, recipient, status, attempts, error), EmailConfiguration (host, port, TLS, user, password encrypted write-only, from, reply-to, admin BCC).
(Full columns: `docs/DATABASE.md`.)

## Workflow
```mermaid
flowchart LR
  E[Domain event after commit] --> R{Matching active rules}
  R --> RC[Resolve recipients inside the event's warehouse scope]
  RC --> T[Render sandboxed template bn/en]
  T --> C1[In-app]
  T --> C2[Email via Celery]
  T --> C3[SMS via adapter - 13.5]
  C2 --> D[Delivery log + retries]
```

## Business rules
1. A role recipient receives an event only if the event's warehouse is inside that assignment's scope.
2. Templates render in a sandbox (whitelisted filters, autoescape); `{{ settings.SECRET_KEY }}` renders nothing.
3. SMTP settings in Master Settings win over `.env`; the password is encrypted and write-only.
4. System notifications BCC the address in `ADMIN_NOTIFICATION_EMAIL` (setting `notifications.admin_bcc`).
5. Dev email goes to Mailpit; the demo sender is the Gmail account whose app password lives only in `.env`.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Bell + notification list | header, /notifications | theme.html header bell | `/notifications/` |
| Notification rules | /admin/notifications/rules | theme.html#settings | `/notification-rules/`, `/event-types/` |
| Email settings + Send test | /admin/settings/email | theme.html#settings | `/email-config/`, `/email-config/test/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| EmailAdapter | send(message) → provider id | Mailpit (SMTP) / in-memory in tests | Gmail app password / client SMTP |
| SmsAdapter (13.5) | send, status, balance | MockSmsAdapter | Bangladeshi gateway adapters |

## Open points
- none
