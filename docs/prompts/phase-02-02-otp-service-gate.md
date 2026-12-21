# Phase 2.2: OTP service, login OTP gate and set-password links

> Phase 2 Comms, OTP and notifications · Branch `feat/br-2.2-otp-service-gate` · Next: `phase-02-03-notification-matrix-backend.md` · ★ use your strongest model and review carefully

## Context
One OTP service for all purposes (login, direct out, requisition collection, set password, mobile sign-in). The login gate sits after Keycloak: the API requires a verified OTP for the session when `br.otp.login_enabled`. Channel: email / SMS / both / user choice (setting) — email now, SMS mocked.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_comms.md (rules 1–2, workflow)
- docs/DECISIONS.md D-BR-006
- docs/upstream/SI-AGENTS.md (auth: how the API validates Keycloak tokens)

## Task
1. Models `OtpChallenge`, `OtpSession` + migration (DATABASE.md).
2. `otp.py::OtpService`: `send(purpose, user|employee|target, ref=None, channel=None)` resolves channel (setting → user pref → fallback), creates challenge (hash with Django's password hasher or HMAC-SHA256 with server secret + salt), sends via adapters with bn/en template `otp.<purpose>`; `verify(challenge_id, code)` with attempts/expiry/lock rules; rate limits per target and per IP (Redis); masks target in responses (`01819-xxx456`, `r***@x.com`).
3. `middleware.py` / DRF permission `OtpGatePermission` applied to all `/api/v1/br/` views (and to core API views for BR-org users via a DRF default permission added in `config/settings/br.py` **only for requests under BR org**): if the setting is on and the token's session (`sid`/`jti`) has no valid `OtpSession`, return 401 `{"code":"otp_required"}`. Exempt: `/br/config/`, `/br/otp/*`, health.
4. API: `POST /br/otp/send/` `{purpose}` → `{challenge_id, channel, masked_target, resend_after}`; `POST /br/otp/verify/` `{challenge_id, code}`; set-password: `POST /br/auth/set-password/request/` (public, by mobile/email, always same response) and `POST /br/auth/set-password/confirm/` `{challenge_id, code, new_password}` → sets the Keycloak password via SI's Keycloak admin adapter.
5. Replace the 1.4 `SetPasswordNotifier` logger with a real implementation (link/code by the resolved channel).
6. Frontend: login step 2 (`features/br-comms/OtpStep.tsx`) shown when any BR call returns `otp_required`: 6 boxes, resend timer, masked target, channel note (mockup #login). Set-password page. Profile: OTP channel preference (when `user_choice`).
7. Settings: `br.otp.login_enabled`, `br.otp.channel`, plus purposes' enable flags. Lock after 3 failed challenges → event `br.otp.locked`; Admin unlock action on the user.
8. Tests: expiry, attempts, resend cooldown, rate limit, channel fallback, gate blocks without OTP and passes after verify, gate cleared on logout/new session, set-password flow end-to-end with Mailpit (integration test using locmem email backend).

**UI rule:** Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n files `frontend/src/i18n/{bn,en}/br-*.json` (Bangla wording from the mockup).

## Do not touch
- Do not install Keycloak SMS/email-OTP plugins; the gate is ours (D-BR-006).
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Login with `sk.cml` → OTP in Mailpit → app opens (screenshot)
- [ ] Switching `br.otp.channel=sms` → code appears in mock outbox
- [ ] Turning the gate off → no OTP step
- [ ] All OTP tests pass
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/DATABASE.md
- docs/modules/br_comms.md
- docs/MANUALS.md (TC-COMMS OTP rows)
- TODO.md: move "2.2" to Done (and "2.3" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 2.2 OTP service, login OTP gate and set-password links` with footer `Refs: 2.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
