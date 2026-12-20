# Phase 2.3: Notification catalogue, matrix, templates and delivery log (backend)

> Phase 2 Comms, OTP and notifications · Branch `feat/br-2.3-notification-matrix-backend` · Next: `phase-02-04-notification-ui.md` · ★ use your strongest model and review carefully

## Context
Admins decide per event which recipients get it on which channel (in-app, email, SMS, push placeholder) with bn/en templates — as in DSCC. Build on SI core notifications where they exist; add only what is missing.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_comms.md (rules 4–8)
- docs/upstream/SI-DATABASE.md and SI code for core notifications (EventType, Rule, Template, Notification, Delivery or equivalent)
- docs/DATABASE.md §br_comms

## Task
1. First inspect core notifications. Write in `docs/DATABASE.md` §br_comms which core tables are reused and which BR tables are needed. Prefer extending core via its rule/template APIs; add BR tables only for what core lacks (likely: SMS channel, recipient kinds based on office posts/scope, matrix UI data, delivery resend).
2. `br_comms/notify/catalogue.py`: `register_event(code, module, name_bn, name_en, recipient_kinds)`; each BR app registers its events in `apps.py.ready()`. `emit(code, *, office, actor, ref, context)` is the single entry point BR code uses (wraps core emit if present).
3. Recipient resolution (`notify/recipients.py`): ACTOR, REQUESTER, APPROVER (current approval step assignees), OFFICE_POST:<post> (users holding that post in the document's office), SCOPE_POST:<post> (users with that post whose scope includes the office), ADMIN.
4. Matrix storage + API `GET/PUT /br/notify/matrix/` (rows events × recipient kinds × channels), templates API with preview `POST /br/notify/templates/preview/`, deliveries API with filters and `resend`, inbox API (`/br/notify/inbox/`, mark read, unread count for the bell).
5. Dispatcher: Celery task per delivery with retry/backoff (3), email via `EmailAdapter`, SMS via `SmsAdapter`, IN_APP stored, PUSH stored as PENDING_DEVICE.
6. Seed default matrix and bn/en templates for the events listed in all module docs (`br_comms/fixtures/default_matrix.json`, templates in `br_comms/templates/notify/<code>.<channel>.<lang>.txt`).
7. Test `test_catalogue_complete`: scan BR code for `emit("…")` codes; every code must be registered and have at least one template per enabled channel.
8. Admin copy: if `BR_ADMIN_COPY_EMAIL` is set, admin events also go there.

## Do not touch
- Do not change core notification code; if a hook is missing, write UPSTREAM-NNN and stop.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Toggling SMS for `br.user.created` then creating a user puts an SMS in the mock outbox (test)
- [ ] Bell unread count API works
- [ ] catalogue completeness test passes
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/DATABASE.md
- docs/API.md
- docs/modules/br_comms.md
- TODO.md: move "2.3" to Done (and "2.4" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 2.3 Notification catalogue, matrix, templates and delivery log (backend)` with footer `Refs: 2.3`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
