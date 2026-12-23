# UPSTREAM-002: Public edition routes (API matrix tests and web router) and a password call on the Keycloak adapter

| Field | Value |
|-------|-------|
| Requested by | BR build, prompt 2.2 |
| Date | 2026-12-21 |
| Status | approved by the owner (2026-12-24, D-BR-048 (22)); to be made in the Smart Inventory repo, see UPSTREAM-BUNDLE.md |
| Target | Smart Inventory, then `git merge upstream/master` here |

## Why BR cannot do it alone
Prompt 2.2 needs a page and two API calls that a person uses **before they can sign in** (choose a password with a code). Core has no place for such things.

## 1. API: public routes under `/api/v1/`
`backend/tests/authz/test_authorization_matrix.py` asserts that every `/api/v1/` route answers an anonymous caller with 401 (`test_anonymous_is_401_on_every_method`) and that the non-`v1` public routes are exactly health, docs and the signed downloads. `test_role_matrix.py` expects every route in `REQUIRES` to pass the gate for a signed-in caller. A real public route breaks all of these.
**BR's workaround (D-BR-019):** `POST /api/v1/br/auth/set-password/request/` and `/confirm/` answer 401 `not_authenticated` unless the request carries the header `X-BR-Public: 1` (the app's page sends it) or a token. They are listed in `tests/authz/edition_matrix.py` as "auth" routes.
**Requested:** let an edition declare public routes (for example `PUBLIC` in `edition_matrix.py`) that the two matrix tests accept without the anonymous 401 rule. Then BR removes the header guard.

## 2. Web: a public route for an edition
`frontend/src/routes/router.tsx` has one public route (`/signin-callback`); every other page sits under `RequireAuth`, which sends a stranger to Keycloak. The set-password page (`features/br-comms/SetPasswordPage.tsx`, built and tested) cannot be reached without a session.
**Requested:** an `editions/` export such as `publicRoutes` that `router.tsx` adds next to `/signin-callback`.
**Until then** the page is not mounted; a new person uses Keycloak's own "forgot password" or an administrator sets the demo password (`BR_DEMO_MODE`).

## 3. Keycloak adapter: set a password
`KeycloakAdminAdapter` has no `set_password(user_id, password)`. BR calls the Admin API through the adapter's own `_request` (`PUT /users/{id}/reset-password`, not temporary) in `apps/br_comms/set_password.py`.
**Requested:** a `set_password` method on the adapter (real and mock), which BR then calls instead.

## 4. The OTP gate and the web client
The web client signs the user out on any 401. BR's OTP gate therefore answers **403** `otp_required`. No core change needed; noted so nobody "fixes" it to 401.
