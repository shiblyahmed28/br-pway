# Module: Email, SMS, OTP and notification matrix

Backend app: `backend/apps/br_comms/` · Frontend: `frontend/src/features/br-comms/` · Built in: Phase 2 · Status: see TODO.md

## Purpose
Delivers every message BR sends (email, SMS, in-app, push placeholder). It runs the OTP service, used for the login gate, direct-out confirmation, requisition collection, set-password links and mobile sign-in. It also provides the admin's notification matrix: for each event, which recipients get it on which channel, with Bangla and English templates and a delivery log. Patterns are reused from the DSCC e-rickshaw project.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.notify.manage` | matrix, templates, channel settings (Admin) |
| `br.notify.log` | delivery log and mock SMS outbox (Admin); resend needs `br.notify.manage` |
| any user | own inbox (bell), own OTP preference |

## Entities
OtpChallenge, OtpSession, SmsOutbox, EventDef, MatrixCell, Template, Delivery. Core notification tables are reused where they exist; 2.3 records the mapping in DATABASE.md. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
sequenceDiagram
  participant U as User
  participant K as Keycloak
  participant A as API (OtpGate)
  participant O as OtpService
  U->>K: username + password
  K-->>U: token
  U->>A: any BR call
  A-->>U: 403 otp_required (if br.otp.login_enabled)
  U->>A: POST /br/otp/send {purpose: LOGIN}
  A->>O: create challenge, channel = setting/user pref
  O-->>U: code by email (Mailpit/Gmail) or SMS (mock)
  U->>A: POST /br/otp/verify {code}
  A-->>U: gate open for this session
```

## Business rules
1. The OTP is 6 digits and only its hash is stored. Valid 5 minutes, 5 attempts, 60 s resend cooldown, max 3 sends per 10 min per target. After 3 failed challenges in a row the account is locked; Admin unlocks it.
2. Channel resolution: `br.otp.channel` = `email` | `sms` | `both` | `user_choice`. With `user_choice` the employee's `otp_channel_pref` is used. If the chosen target is missing (no email), fall back to the other channel. If neither exists, refuse with a clear message.
3. SMS goes through `SmsAdapter.send(to, text, sender)`. `mock` writes to SmsOutbox with status `MOCKED`. Real providers are stubs that raise `NotConfigured` until configured. Bangla SMS text is kept under 70 characters for each part.
4. Email: `EMAIL_MODE=mailpit|gmail`. A Gmail rate guard (setting `br.email.daily_cap`, default 450) queues anything above the cap for the next day and warns the Admin.
5. Every event code emitted by BR code is registered in EventDef. A test fails if an emitted code is missing.
6. Recipient kinds: ACTOR, REQUESTER, APPROVER (current step), OFFICE_POST:<post> (that post in the document's office), SCOPE_POST:<post> (that post in every office whose scope includes the document's office), ADMIN.
7. Templates are sandboxed Django templates with bn and en versions. If one is missing, the other language is used. Preview uses sample context.
8. Deliveries are sent by Celery with retry and backoff (3 tries). Failed deliveries can be resent from the log. PUSH deliveries are stored as `PENDING_DEVICE`.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Login OTP step | /login (step 2) | theme.html#login | /br/otp/send, /verify |
| Notification matrix | /br/settings/notifications | theme.html#settings (Notifications) | /br/notify/matrix/ |
| Templates editor + preview | /br/settings/templates | — | /br/notify/templates/ |
| Delivery log + resend | /br/settings/deliveries | — | /br/notify/deliveries/ |
| Mock SMS outbox | /br/dev/sms-outbox | — | /br/dev/sms-outbox/ |
| Bell inbox drawer | header | theme.html (bell) | /br/notify/inbox/ |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.otp.login_enabled` | true | login OTP gate |
| `br.otp.channel` | `sms` (e-mail while nobody chose and `SMS_PROVIDER=mock`, D-BR-124) | email / sms / both / user_choice |
| `br.otp.direct_out_enabled` | true | OTP before direct out |
| `br.otp.direct_out_recipient` | `issuer` | issuer / receiver / both |
| `br.otp.req_collect_enabled` | true | OTP when a requester collects items |
| `br.otp.mobile_signin_enabled` | true | OTP sign-in to the mobile app |
| `br.email.daily_cap` | 450 | Gmail guard |
| `br.notify.body_retention_days` | 180 | days the text of a notification is kept; a nightly job (03:30) blanks older text and keeps the log row; 0 keeps it |
| `br.sms.sender` | `BR PWAY` | masked sender (≤11 chars) |

## One role notice, one code box, one set-password text (2026-12-26)
- **One "role assigned" notice.** Core has its own rule `rbac.assignment.created` ("Role granted", e-mail and in-app to the person). BR sends `br.role.assigned` (matrix, Bangla and English wording, person and Admin). Both on meant two notices for one role, so the seed step `one_role_notice` (order 56, `br_comms/seeds.py`) switches core's rule off. It is rule data, core code is not touched. On an install made before, run `make seed-br a="--only one_role_notice"` once. A new user now gets three mails: account created, role assigned, set-password link.
- **Sign-in code boxes** are cleared after a wrong code, so the next code can be typed at once (Continue stays disabled until six digits).
- **Set-password page opened from a mailed link** says that a code goes to the address of the link; the one "Send the code" is the button.

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.otp.locked` | ADMIN (in-app, e-mail); bridged from the event bus |
| `br.email.cap_reached` | ADMIN (in-app, e-mail); bridged from the event bus |
| all module events | listed in `notify/events.py`; defaults in `fixtures/default_matrix.json`; each module doc has its own table |

Links and values of a message: D-BR-089 (`notify/links.py`; `ref` is a number people know, never an internal id).

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| Email | `EmailAdapter` | Mailpit | Gmail SMTP / BR mail server |
| SMS | `SmsAdapter` | `MockSmsAdapter` (outbox page) | CloudXino (D-BR-084); BulkSMSBD, MiM SMS, SendMySMS are stubs |

## Built in 2.1 (adapters and mock outbox)
- `adapters/email.py` `EmailAdapter.send(to, subject, text, html=None, attachments=[])` over Django mail; `EMAIL_MODE` picks Mailpit or Gmail. `services.send_email` adds the daily cap guard and records every mail in `br_comms_emailoutbox`; `services.send_queued` and the beat job send the queue.
- `adapters/sms/`: `SmsAdapter.send(to, text, sender) -> SmsResult`; `mock` (writes `SmsOutbox`, status MOCKED), `cloudxino` (real HTTP), `bulksmsbd`, `mimsms`, `sendmysms` (stubs raising `NotConfigured`); `get_sms_adapter()` reads `SMS_PROVIDER`. `services.send_sms` normalises the number and takes the sender from `br.sms.sender`.
- `count_segments(text)`: GSM 7-bit 160 / 153 per part; any Bangla letter makes the message UCS-2: 70 / 67 per part.
- Screen `/br/dev/sms-outbox` and `GET /br/dev/sms-outbox/` (any member while `BR_DEMO_MODE` is on, otherwise `br.notify.log`). `make mail-test TO=...`.
- The event `br.email.cap_reached` is published through core's event bus; 2.3 registers it in the notification catalogue so it reaches the Admin.

## Built in 2.2 (OTP service and gate)
- `otp.py` `OtpService.send / verify`, channel resolution, masks, limits (cache), lock and unlock, `OtpSession` bookkeeping; `authentication.py` the gate; `set_password.py` and `notifier.py`; endpoints in docs/API.md.
- Screens: the code step is drawn by `BrShell` itself when `/me` answers `otp_required` (`features/br-comms/OtpStep.tsx`); `/br/otp-preference`; `SetPasswordPage` is built but not mounted.
- Wording of the code messages lives in `otp_messages.py` until 2.3 moves it to the template editor.
- A sign-in code e-mail is `urgent`: it is sent even over the daily cap.
- Decisions: D-BR-019.

Set password (CR-108): `POST /api/v1/br/auth/set-password/{request,confirm}/` are public on purpose (listed in `PUBLIC` of `tests/authz/br_matrix.py`); the one-time code and the rate limits are the guard. The page is `/br/set-password[/<token>]`, one of `PUBLIC_ROUTES` in `frontend/src/routes/router.tsx`. The password is set through core's `KeycloakAdminAdapter.set_password`.
## Built in 2.3 (notification catalogue, matrix, wording, log; backend)
- **Catalogue:** `notify/catalogue.py::register_event(code, module, name_bn, name_en, recipient_kinds, variables=, admin_copy=)`; the events of all module docs are in `notify/events.py`, a module with a new event adds it there or in its `apps.py`.
- **Entry point:** `notify.services.emit(code, *, office, actor, ref=(type, id), context)`. Call it inside the transaction of the change: deliveries are saved with it and e-mail/SMS leave after commit. It never raises into the caller (a failure is logged) and an unregistered code raises `UnknownEvent`.
- **Context keys read by recipient kinds:** `subject_user_id`, `requester_user_id`, `approver_user_ids` (the approval step assignees; the caller resolves them until the approval chains of phase 3/4 exist), `extra_office_ids` (a second office, e.g. the destination of a transfer). Everything else is wording data (`challan_no`, `month`, …).
- **Recipient kinds** (`notify/recipients.py`): ACTOR, SUBJECT (the person it is about), REQUESTER, APPROVER, ADMIN (BR-ADMIN role and super admins), `OFFICE_POST:<post>` (holders in the office), `SCOPE_POST:<post>` (holders of that post, anywhere, whose scope for that role reaches the office).
- **Matrix:** missing cell = off; defaults seeded at migrate. Channels IN_APP (stored, SENT at once; the inbox), EMAIL, SMS (queued, task `br_comms.deliver_notification`, 3 tries, backoff 30 s then 60 s; a bad address or missing provider keys fail at once; beat task `br_comms.requeue_notifications` every 5 minutes picks up rows a restart left PENDING), PUSH (stored as PENDING_DEVICE until devices exist, phase 8).
- **Quiet** (demo seed only, D-BR-099): inside `notify.quiet()` nothing is written; with `quiet(channels_only=True)` the in-app message is written and e-mail and SMS become SKIPPED rows with reason `demo_history`.
- **One message per person and channel** even when several kinds reach them. No address or no wording is a SKIPPED row with a reason (`no_address`, `no_template`), never a silent loss.
- **Wording:** default files `templates/notify/<code>.<channel>.<lang>.txt` (EMAIL: first line `Subject: …`), the Admin's rows override. Sandboxed Django templates (core's `notifications.sandbox`: no `load`, `include`). Language is the recipient's.
- **Admin copy:** with `BR_ADMIN_COPY_EMAIL` set, events marked `admin_copy` are also e-mailed there.
- **Bus bridge:** `br.otp.locked` and `br.email.cap_reached` published on core's event bus become notifications (`notify/bridge.py`).
- **Emitted so far:** `br.user.created` (HRM `create_login`). The other events are emitted by their modules as those are built (TODO.md).
- Decisions: D-BR-020.

## Built in 2.4 (notification screens)
- `/br/settings/notifications` (`NotificationMatrixPage`, `br.notify.manage`): modules, events with bn/en names, recipient rows, a switch per channel, SMS provider indicator, changes saved together (each real change is written to the audit log: `br_comms.matrix.changed`, `br_comms.template.changed`, `br_comms.template.reset`).
- `/br/settings/templates` (`TemplatesPage`, `br.notify.manage`): event, channel and language pickers, variable list, live preview (debounced, calls `templates/preview/`), SMS part counter, save, back to default.
- `/br/settings/deliveries` (`DeliveriesPage`, `br.notify.log`): filters (event, channel, status, from, to, search), detail drawer, Send again.
- Bell (`layouts/br/BellDrawer.tsx`, replaces core's bell in `BrShell`): BR unread count (polled every 30 s) plus core's own unread count; drawer lists the BR inbox in the language of the screen (the list is asked for again when the language is switched; an in-app row keeps both languages, `subject_alt`/`body_alt`, rows from before keep the one they were written in); a message opens its `link` (paths inside the app only); "Other notifications" opens core's page.
- Menu: three entries in the Admin group.

## Open points
- Masked SMS sender registration with BTRC goes through the chosen gateway (later).

## Approval steps (D-BR-091)
| Event | Sent to | Channels | When |
|---|---|---|---|
| `br.approval.next_step` | the approvers of the step (and delegates) | in-app, e-mail | a second or later approval step opens, or a core document waits |

Core's `approval.requested` mail is skipped with reason `br_sends_this`. The sender is `br_store/approval_notices.py`.

## Phone registration (9.3, D-BR-095)
`PushDevice` keeps one row per phone; it belongs to the person who signed in there last (`devices.py`). Nothing is pushed yet: a push service has not been chosen. Events `br.req.return_requested`, `br.req.return_accepted` and `br.req.return_refused` have rows in the default matrix (`fixtures/default_matrix.json`).
