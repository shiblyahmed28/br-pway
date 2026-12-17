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

## Open points
- none
