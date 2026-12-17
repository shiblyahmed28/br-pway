# Phase 0.3: Keycloak identity: realm as code, JWT, JIT users

> Smart Inventory · Phase 0 — Foundation · Previous: `phase-00-02-backend-core.md` · Next: `phase-00-04-frontend-shell.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 0.2 is built (see `TODO.md` → Done). This step makes Keycloak the identity provider: realm exported as code, DRF trusts only validated Keycloak JWTs, users are created on first login. Authorization stays in our database (built in 1.3).

## ⚠️ Needs the human
- Approve the exact version and SHA-256 of the `for-keycloak/email-otp-authenticator` jar that you propose (show the release URL). Wait for the OK before adding it.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/DECISIONS.md D-004, D-025
- docs/modules/accounts.md
- docs/DEPLOY.md (Keycloak variables)
- docs/CONCEPT.md §7, §8, §98 (business background)

## Task
1. Create `deploy/keycloak/realm-export.json`: realm `smart-inventory`; clients `si-web` (public, standard flow + PKCE S256 only, **no direct access grants**, explicit redirect URIs and web origins — never `*`), `si-api` (audience mapper), `si-admin` (confidential service account with manage-users, view-events, manage-events). No secrets in the file (inject from env at import).
2. Realm settings: login with username or email, duplicate emails off, password policy (length ≥ 10, upper, lower, digit, not username, history 5), brute-force detection (lockout after 5 failures, 15 min), login + admin events on, SMTP → Mailpit in dev, OTP policy with recovery codes, WebAuthn optional, required action CONFIGURE_TOTP available.
3. `deploy/keycloak/Dockerfile`: Keycloak 26.x + the approved email-OTP jar verified by SHA-256 at build + a `spectrum` login theme in `deploy/keycloak/themes/spectrum/` using the Classic tokens from `docs/mockup/README.md` and bilingual labels (match `theme.html#login`). Keycloak served under `/auth/` through nginx.
4. Backend `backend/core/accounts/`: `User` model (keycloak_sub unique, username, email, display_name, is_active, is_super_admin, last_login_at), DRF authentication class validating RS256 JWT via cached JWKS (issuer, audience `si-api`, exp/nbf, 30 s skew), just-in-time user creation (exactly one row per `sub` even under concurrency), inactive user → 401.
5. `GET /api/v1/me/` returns the user basics (permissions are empty until 1.4).
6. Test helpers in `backend/core/accounts/tests/`: local RSA key + fake JWKS + token factory, used by every later test.

**Do not touch:** user management screens (1.5); login history / force logout (2.1); AD/LDAP federation (14.4); SMS OTP (13.5); the React login flow (0.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Keycloak owns passwords. Never store, log or display a password.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.

## Acceptance criteria
- [ ] Realm imports automatically on a fresh `make up`; Keycloak admin console shows clients `si-web`, `si-api`, `si-admin`
- [ ] Expired, wrong-issuer, wrong-audience and tampered tokens → 401 (tests)
- [ ] Two parallel first requests with the same new `sub` create one user (test)
- [ ] Deactivated user with a valid token → 401
- [ ] Password grant is disabled for `si-web` (request with `grant_type=password` fails — show the curl)
- [ ] No secret in the realm export or repo (gitleaks clean)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 0.3")
- `docs/modules/accounts.md`: as built
- `docs/DEPLOY.md`: Keycloak notes
- `docs/DECISIONS.md`: the pinned extension version + checksum
- `TODO.md`: move "0.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(accounts): 0.3 keycloak identity: realm as code, jwt, jit users` with footer `Refs: 0.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
