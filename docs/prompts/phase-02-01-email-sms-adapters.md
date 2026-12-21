# Phase 2.1: Email (Mailpit/Gmail) and SMS adapters with mock outbox

> Phase 2 Comms, OTP and notifications · Branch `feat/br-2.1-email-sms-adapters` · Next: `phase-02-02-otp-service-gate.md`

## Context
BR sends OTP and notifications by email now and SMS later (mocked). Pattern reused from the DSCC project: `EMAIL_MODE=mailpit|gmail`, SMS provider interface with a mock outbox page and stubs for BulkSMSBD, MiM SMS and SendMySMS.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_comms.md
- docs/DECISIONS.md D-BR-006, D-BR-007
- docs/DEPLOY.md (env vars)

## Task
1. `backend/apps/br_comms/adapters/email.py`: `EmailAdapter.send(to, subject, text, html=None, attachments=[])` using Django email; `EMAIL_MODE` selects host settings (Mailpit: host `mailpit`, port 1025, no TLS; Gmail: values from env). Daily cap guard (`br.email.daily_cap`) counting today's sent emails; over cap → queue for tomorrow + admin warning event.
2. `adapters/sms/base.py` (`SmsAdapter` with `send(to, text, sender) -> SmsResult`), `mock.py` (writes `SmsOutbox` row status MOCKED), `bulksmsbd.py`, `mimsms.py`, `sendmysms.py` (classes with config fields from env, `send` raises `NotConfigured` with a clear message unless keys are present; real HTTP calls left as TODO with the vendor doc URL in a comment). Factory `get_sms_adapter()` from `SMS_PROVIDER`.
3. Model `SmsOutbox` + migration. Bangla segment counter helper (UCS-2: 70 chars single, 67 per part).
4. Page `GET /br/dev/sms-outbox/` (API + simple React page `features/br-comms/SmsOutboxPage.tsx`, only when `BR_DEMO_MODE` or permission `br.notify.log`).
5. `make mail-test TO=x@y` target sending a test email in the current mode.
6. Keycloak: document in DEPLOY.md how to set realm SMTP to the same account (Mailpit in dev).
7. Build an adapter interface plus a MockAdapter. The real adapter comes later; a setting chooses the adapter.

## Do not touch
- Never log full email/SMS bodies containing OTP codes outside the outbox/delivery tables; never commit credentials.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] `make mail-test` delivers to Mailpit (screenshot)
- [ ] Mock SMS appears in the outbox page
- [ ] Real providers raise NotConfigured without keys (test)
- [ ] Cap guard test
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/DEPLOY.md
- docs/DATABASE.md
- docs/API.md
- TODO.md: move "2.1" to Done (and "2.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 2.1 Email (Mailpit/Gmail) and SMS adapters with mock outbox` with footer `Refs: 2.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
