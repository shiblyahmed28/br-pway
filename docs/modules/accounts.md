# Module: Accounts (users, profiles, employees, preferences)

Backend app: `backend/core/accounts/` · Frontend: `frontend/src/features/accounts/ (+ frontend/src/auth/)` · Built in: 0.3, 1.2 · Status: see TODO.md

## Purpose
Local user records linked to Keycloak identities, user profiles, the employee master (people who may receive stock without logging in) and per-user preferences (language, theme, colours, density, saved filters, dashboard layout).

## Users and permissions
| Role / permission | Can |
|---|---|
| `users.user.view/create/edit/deactivate` | manage users in own organization |
| `users.user.reset_password` | send a Keycloak reset-password email |
| `users.session.force_logout` | end another user's sessions |
| every user | edit own profile and preferences |

## Entities
User (keycloak_sub unique, username, email, display name, is_active, is_super_admin), UserProfile (designation, phone, photo, org unit, employee link), Employee (employee no, names bn/en, designation, org unit, optional user), UserPreferences.
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. Keycloak owns passwords; the app never stores, logs or shows one. Admins can only trigger reset emails.
2. Users are created in Keycloak first, then locally; if the local insert fails, the Keycloak user is removed (compensation).
3. Deactivating a user disables it in Keycloak and ends all sessions; users are never deleted.
4. First request with a new valid token provisions the user just-in-time (exactly one row per `sub`, even under concurrency).
5. Super Admin is bootstrapped by `manage.py create_super_admin`; only super admins manage super admins.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Users list / form / detail | /admin/users | theme.html#stock (list pattern) | `/users/` |
| Employees | /admin/employees | list pattern | `/employees/` |
| My profile & preferences | /me | theme.html (header user menu) | `/me/`, `/me/preferences/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| KeycloakAdminAdapter | create/update/enable/disable user, reset email, sessions, logout | MockKeycloakAdmin (recorded responses) in tests; real container in dev | client Keycloak / AD-LDAP federation |

## As built (0.3)
- `core/accounts/models.py` `User`: `keycloak_sub` (unique), `username` (unique), `email`, `display_name`, `is_active`, `is_super_admin`, `last_login_at`. No password field. `AUTH_USER_MODEL = accounts.User`; `django.contrib.auth` is not installed (D-028).
- `authentication.KeycloakJWTAuthentication` validates the token (see `docs/API.md` Authentication); `services.provision_user` creates or updates the row from claims (profile follows Keycloak; `is_active` and `is_super_admin` never come from a token; `last_login_at` refreshed at most every 5 minutes).
- `GET /api/v1/me/`: the caller's own basics. `organizations` and `permissions` are empty until 1.1 / 1.4.
- Test helpers for every later test: `core/accounts/tests/jwt_helpers.py` (local RSA key, `FakeJWKSClient`, `make_token`) and `fixtures.py` (autouse `fake_jwks`, `token_factory`, `auth_client`, `user_factory`), registered in `backend/conftest.py`.
- Cross-app `backend/tests/test_authorization_matrix.py` lists every `/api/v1/` route with its expected result for a signed-in user without permissions; a new route fails the suite until it is added.
- Not built yet (later sub-phases): user management API and screens (1.2/1.5), user administration through the Keycloak admin adapter (1.2; the adapter itself exists since 0.5), login history and force logout (2.1).

## Open points
- none

## As built (0.5)
- `adapters/keycloak_admin.py`: `KeycloakAdminAdapter` (`ensure_user`, `delete_user`) with `MockKeycloakAdmin` (in memory) and `HttpKeycloakAdmin` (Admin API, `si-admin` client credentials, secret from `.env`, never logged). Chosen by `ADAPTERS["keycloak_admin"]` (`KEYCLOAK_ADMIN_ADAPTER`).
- `seed.py`: the 12 demo users of `docs/MANUALS.md`, created once and never modified; `--reset` leaves them alone: deleting a Keycloak user gives the next one a new id, and the local row of someone who already signed in would then clash (D-029); use `make down v=-v` to start from nothing. Local `accounts_user` rows still appear on first login (D-029).
