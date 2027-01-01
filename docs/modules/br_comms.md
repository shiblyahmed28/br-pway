# Module: Email, SMS, OTP and notification matrix

Backend app: `backend/apps/br_comms/` · Frontend: `frontend/src/features/br-comms/` · Built in: Phase 2 · Status: see TODO.md

## Purpose
Delivers every message BR sends (email, SMS, in-app, push). It runs the OTP service, used for direct-out confirmation and requisition collection. The codes of the login belong to `br_login` (docs/modules/login.md), which sends them with the text and channel rules of this module. It also tells a new person where to log in. It also provides the admin's notification matrix: for each event, which recipients get it on which channel, with Bangla and English templates and a delivery log. Patterns are reused from the DSCC e-rickshaw project.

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
  participant U as Storekeeper
  participant A as API
  participant O as OtpService
  U->>A: POST /br/otp/send {purpose: DIRECT_OUT}
  A->>O: create challenge, channel = setting/user pref
  O-->>U: code by SMS or e-mail
  U->>A: POST /br/otp/verify {code}
  A-->>U: right, or wrong with the tries left
```

## Business rules
1. The OTP is 6 digits and only its hash is stored. Valid 5 minutes, 5 attempts, 60 s resend cooldown, max 3 sends per 10 min per target. After 3 failed challenges in a row the account is locked; Admin unlocks it.
2. Channel resolution: `br.otp.channel` = `email` | `sms` | `both` | `user_choice`. With `user_choice` the employee's `otp_channel_pref` is used. If the chosen target is missing (no email), fall back to the other channel. If neither exists, refuse with a clear message.
3. SMS goes through `SmsAdapter.send(to, text, sender)`. `mock` writes to SmsOutbox with status `MOCKED`. The real one (CloudXino) raises `NotConfigured` until its keys are set. Bangla SMS text is kept under 70 characters for each part.
4. Email: `EMAIL_MODE=mailpit|gmail`. A Gmail rate guard (setting `br.email.daily_cap`, default 450) queues anything above the cap for the next day and warns the Admin.
5. Every event code emitted by BR code is registered in EventDef. A test fails if an emitted code is missing.
6. Recipient kinds: ACTOR, REQUESTER, APPROVER (current step), OFFICE_POST:<post> (that post in the document's office), SCOPE_POST:<post> (that post in every office whose scope includes the document's office), ADMIN.
7. Templates are sandboxed Django templates with bn and en versions. If one is missing, the other language is used. Preview uses sample context.
8. Deliveries are sent by Celery with retry and backoff (3 tries). Failed deliveries can be resent from the log. PUSH is queued the same way, for people with the app only (14.5).

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Notification matrix | /br/settings/notifications | theme.html#settings (Notifications) | /br/notify/matrix/ |
| Templates editor + preview | /br/settings/templates | — | /br/notify/templates/ |
| Delivery log + resend | /br/settings/deliveries | — | /br/notify/deliveries/ |
| Mock SMS outbox | /br/dev/sms-outbox | — | /br/dev/sms-outbox/ |
| Inbox drawer, button "Messages" | blue bar | theme.html (bell) | /br/notify/inbox/ |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.otp.channel` | `sms` (e-mail while nobody chose and `SMS_PROVIDER=mock`, D-BR-124) | email / sms / both / user_choice |
| `br.otp.direct_out_enabled` | true | OTP before direct out |
| `br.otp.direct_out_recipient` | `incharge` | incharge (the SSAE) / issuer / receiver / both (SSAE and receiver) |
| `br.otp.req_collect_enabled` | true | Code of the SSAE before items leave the store on a requisition (13.4); goes to whom `br.otp.direct_out_recipient` says |
| `br.email.daily_cap` | 450 | Gmail guard |
| `br.notify.body_retention_days` | 180 | days the text of a notification is kept; a nightly job (03:30) blanks older text and keeps the log row; 0 keeps it |
| `br.sms.sender` | `BR PWAY` | masked sender (≤11 chars) |
| `br.sms.daily_limit` | 1000 | SMS parts per day, codes included; after it only codes and login links go; the Admin is warned at 80% |

## One role notice (2026-12-26)
- **One "role assigned" notice.** Core has its own rule `rbac.assignment.created` ("Role granted", e-mail and in-app to the person). BR sends `br.role.assigned` (matrix, Bangla and English wording, person and Admin). Both on meant two notices for one role, so the seed step `one_role_notice` (order 56, `br_comms/seeds.py`) switches core's rule off. It is rule data, core code is not touched. On an install made before, run `make seed-br a="--only one_role_notice"` once. A new user now gets three mails: account created, role assigned, the page of the first login.

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.otp.locked` | ADMIN (bell, push, and the admin copy address); bridged from the event bus |
| `br.email.cap_reached` | ADMIN (bell, push, and the admin copy address); bridged from the event bus |
| all module events | listed in `notify/events.py`; defaults in `fixtures/default_matrix.json`; each module doc has its own table |

Links and values of a message: D-BR-089 (`notify/links.py`; `ref` is a number people know, never an internal id).

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| Email | `EmailAdapter` | Mailpit | Gmail SMTP / BR mail server |
| SMS | `SmsAdapter` | `MockSmsAdapter` (outbox page) | CloudXino (D-BR-084) |
| Push | `PushAdapter` | `MockPushAdapter` (delivery log) | Firebase, FCM HTTP v1 (14.5) |

## Built in 2.1 (adapters and mock outbox)
- `adapters/email.py` `EmailAdapter.send(to, subject, text, html=None, attachments=[])` over Django mail; `EMAIL_MODE` picks Mailpit or Gmail. `services.send_email` adds the daily cap guard and records every mail in `br_comms_emailoutbox`; `services.send_queued` and the beat job send the queue.
- `adapters/sms/`: `SmsAdapter.send(to, text, sender) -> SmsResult`; `mock` (writes `SmsOutbox`, status MOCKED), `cloudxino` (real HTTP); `get_sms_adapter()` reads `SMS_PROVIDER`. `services.send_sms` normalises the number and takes the sender from `br.sms.sender`.
- `count_segments(text)`: GSM 7-bit 160 / 153 per part; any Bangla letter makes the message UCS-2: 70 / 67 per part.
- Screen `/br/dev/sms-outbox` and `GET /br/dev/sms-outbox/` (any member while `BR_DEMO_MODE` is on, otherwise `br.notify.log`). `make mail-test TO=...`.
- The event `br.email.cap_reached` is published through core's event bus; 2.3 registers it in the notification catalogue so it reaches the Admin.

## Codes (2.2, changed in 12.2)
- `otp.py` `OtpService.send / verify`, channel resolution, masks, limits (cache), lock and unlock; endpoints in docs/API.md. The login gate, the end-session call and the set-password pages and endpoints are gone: `br_login` does all of it. The table `OtpSession` is not written any more; its rows of before are kept.
- `notifier.py` `MessageLoginNotifier`: tells a person that a login is ready (`/login/first`) or where to choose a new password (`/login/forgot`). The message carries the page only, no secret.
- Mobile numbers are stored as `01XXXXXXXXX`; the SMS adapter gets `+8801XXXXXXXXX`.
- `/br/otp-preference` is the person's own channel. Wording of the code messages: `otp_messages.py`. A code e-mail is `urgent`: it is sent even over the daily cap. Decisions: D-BR-019, D-BR-125.

## Built in 2.3 (notification catalogue, matrix, wording, log; backend)
- **Catalogue:** `notify/catalogue.py::register_event(code, module, name_bn, name_en, recipient_kinds, variables=, admin_copy=)`; the events of all module docs are in `notify/events.py`, a module with a new event adds it there or in its `apps.py`.
- **Entry point:** `notify.services.emit(code, *, office, actor, ref=(type, id), context, leave_out=())`. `leave_out` names matrix cells, (recipient kind, channel), that a rule of the caller switches off for this event (`br.return.recipients`, 14.4). Call it inside the transaction of the change: deliveries are saved with it and e-mail/SMS leave after commit. It never raises into the caller (a failure is logged) and an unregistered code raises `UnknownEvent`.
- **Context keys read by recipient kinds:** `subject_user_id`, `requester_user_id`, `approver_user_ids` (the approval step assignees; the caller resolves them until the approval chains of phase 3/4 exist), `extra_office_ids` (a second office, e.g. the destination of a transfer). Everything else is wording data (`challan_no`, `month`, …).
- **Recipient kinds** (`notify/recipients.py`): ACTOR, SUBJECT (the person it is about), REQUESTER, APPROVER, ADMIN (BR-ADMIN role and super admins), `OFFICE_POST:<post>` (holders in the office), `SCOPE_POST:<post>` (holders of that post, anywhere, whose scope for that role reaches the office).
- **Matrix:** missing cell = off; defaults seeded at migrate. Channels IN_APP (stored, SENT at once; the inbox), EMAIL, SMS (queued, task `br_comms.deliver_notification`, 3 tries, backoff 30 s then 60 s; a bad address or missing provider keys fail at once; beat task `br_comms.requeue_notifications` every 5 minutes picks up rows a restart left PENDING), PUSH (the same queue, 14.5). Numbers of papers and dates in a Bangla text have Bangla digits (BUG-233).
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
- Messages in the blue bar (`layouts/br/BellDrawer.tsx`): BR unread count (polled every 30 s) plus core's own unread count; drawer lists the BR inbox in the language of the screen (the list is asked for again when the language is switched; an in-app row keeps both languages, `subject_alt`/`body_alt`, rows from before keep the one they were written in); a message opens its `link` (paths inside the app only); "Other notifications" opens core's page.
- Menu: three entries in Master settings.

## Open points
- Masked SMS sender registration with BTRC goes through the chosen gateway (later).

## Approval steps (D-BR-091)
| Event | Sent to | Channels | When |
|---|---|---|---|
| `br.approval.next_step` | the approvers of the step (and delegates) | bell, push, SMS without the app | a second or later approval step opens, or a core document waits |
| `br.approval.reminder` | who is asked | bell, push, SMS without the app | the paper waited `br.approval.reminder_days`, and again after as many (13.1) |
| `br.approval.den_may_act` | the DEN | bell, push, SMS without the app | the day the DEN may answer too (13.1) |
| `br.paper.approved`, `br.paper.sent_back`, `br.paper.rejected` | who sent the paper | in-app | the answer, for kinds without a message of their own (13.1, `docs/modules/approvals.md`) |

Core's `approval.requested` mail is skipped with reason `br_sends_this`. The sender is `br_store/approval_notices.py`.

## Phone registration (9.3, D-BR-095)
`PushDevice` keeps one row per phone; it belongs to the person who signed in there last (`devices.py`). How a push is sent: "Channels (14.5)" below. Events `br.req.return_requested`, `br.req.return_accepted` and `br.req.return_refused` have rows in the default matrix (`fixtures/default_matrix.json`).

## Channels (14.5)
The rule of `docs/WORKFLOW.md`: codes by SMS, everything else by push and bell, other SMS only to a person without the app, the monthly return by e-mail.
- **Who has the app:** a `PushDevice` seen in the last 60 days (`devices.ACTIVE_DAYS`), while push can really reach it: not when the Firebase file is missing, and not when push is a mock beside a real SMS gateway.
- **emit():** a PUSH row is written only for a person with the app. Their SMS row is SKIPPED with reason `has_app`. When Firebase says that the app is gone from every phone, the push is FAILED (`no_device`), the token is deleted and the SMS goes after all. "Send again" in the delivery log refuses an SMS to a person with the app. When Firebase is only down, the push is tried three times; the bell has the message.
- **Text of a push:** `notify/push_text.py`, one short text per group of events, without names, items or quantities, because it shows on a locked phone. The Admin may write other words per event (Message wording, channel Push); a wording with a `{{ value }}` is refused.
- **Payload:** `notification {title, body}` and `data {link, message}`; the app opens `link`.
- **Default matrix:** the events of the table in `docs/WORKFLOW.md` have bell, push and SMS; all others bell and push; e-mail only `br.return.submitted`, `br.return.not_submitted`, `br.report.scheduled` and the welcome of a new user. Migration `0009` switches the older defaults off and leaves every switch the Admin has changed.
- **New events:** `br.req.issued` (requester, items handed out), `br.sms.near_limit` (Admin). `br.transfer.ordered` and `br.transfer.dispatched` also tell the officer who ordered it.
- **Cost guard:** `SmsDay` counts the SMS parts of each day. Over `br.sms.daily_limit` a message is FAILED with reason `sms_limit`; `send_sms(urgent=True)` (codes, login links) always goes.
- **Admin page:** `/br/settings/notifications` shows for SMS and push whether it is a mock or which key is missing, the SMS of today and the number of phones.
- **Checks:** `make sms-check to=01…` and `make push-check to=<user name or number>` send one real message, or say what is missing.
