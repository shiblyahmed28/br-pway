# Changelog: Smart Inventory

Format: newest first. Each phase close is a `phase-<n>` tag; milestones get release tags (`v0.1.0`, `v1.0.0`, `v1.4.0`,
`v1.5.0`, `v1.6.0`, `v1.7.0`, `v2.0.0`). Agents add their entries under **Unreleased** (Added / Changed / Fixed / Security).

## Unreleased

- 2.2 settings registry, backend (2026-12-18): `core/settings_registry` (setting definitions in code with values resolved item → warehouse → organization → system → default, encrypted secret settings, module flags with `require_module`, terminology overrides, gap-free number series with fiscal-year reset); endpoints `/settings/`, `/feature-flags/`, `/terminology/`, `/number-series/`; attachment size and types are now Master Settings; D-040.
- 2.1 audit, sessions and attachments, backend (2026-12-18): `core/audit` (append-only `AuditLog` with a Postgres trigger, audit entries from every organizations/accounts/rbac write, login history synced from Keycloak every 5 minutes, API sessions with force logout by session or by user) and `core/files` (attachments with content sniffing, sha256 and 5-minute signed download links); endpoints `/audit-logs/`, `/login-events/`, `/sessions/`, `/users/{id}/force-logout/`, `/me/sessions/`, `/me/login-events/`, `/attachments/`; new dependency `maxminddb`; D-039.
- After phase 1: unique constraint for active assignments (migration `rbac.0002`), more `organizations.*` events, `orgadmin` also a member of DEMO-2.
- Phase 1 closed (2026-12-18): organizations, users, RBAC and their screens; audit CLEAN, review fixes B1/B2/S1-S9 (D-038).
- Phase 1 review fixes (2026-12-18, D-038): role edits follow the can't-grant rules (B1); people in several organizations are managed by a super admin only (B2); unit-scoped cost centres, memberships and assignments; head of unit must be a member; only a super admin deactivates an organization; `organizations.*` events; a deactivated membership grants nothing; production refuses the mock Keycloak admin adapter.
- 1.6 (2026-12-18): manual test cases TC-ORG/TC-USR/TC-RBAC with run log, Playwright spec `phase1-cases.spec.ts`; fixes: not-allowed page for admin URLs (BUG-001), server preferences adopted on a new browser (BUG-002), demo profiles get their unit on re-seed (BUG-003).
- 1.5 screens (2026-12-18): organization profile and branding, organization unit tree, users (list, form, detail with Profile / Memberships / Roles / Sessions), employees, roles and role editor, my profile, preferences synced to the server and migrated from the browser; organization switcher in the header; menu filtered by permission; shared `DataTable`, `FilterBar`, `StatusTag`, `PermissionGate`, `ConfirmDangerous`, form helpers; `GET /users/?role=`; Keycloak admin calls send the public address so e-mail links work from a browser; Playwright spec for create user -> e-mail -> password -> sign-in -> assign role -> menu changes; D-036.
- 1.4 permissions enforced (2026-12-18): `RequiresPermission` + `required_permission`, `ScopedQuerysetMixin` (out of scope = 404), startup system check `rbac.E001/E002`, all super-admin placeholders replaced by permission codes (new `users.employee.view/manage`), `/me/` lists effective permissions with scope, API for `/permissions/`, `/roles/` (+permissions), `/role-assignments/`, `/users/{id}/effective-access/`, role-edit can't-grant guard, frontend `useCan()`, `backend/tests/authz/` (route x seeded role matrix), empty-page `count` fix kept, D-035.
- 1.3 RBAC engine (2026-12-18): `core/rbac` (permission registry + `sync_permissions`, Role, RolePermission, RoleAssignment with scope modes and validity dates), `effective_scope()` with request + Redis cache and per-organization version bump, can't-grant and self-assignment guards, default roles and demo assignments seeder, `CACHES` on Redis, local demo user rows created by the accounts seeder, `organizations.org_unit.changed` event, D-034.
- 1.2 users, employees, preferences, Keycloak admin adapter (2026-12-18): `/users/` (+deactivate, reactivate, reset-password), `/employees/`, `/me/preferences/`, `/me/` profile and preferences; `UserProfile`, `Employee`, `UserPreferences` (accounts 0002); `KeycloakAdminAdapter` user administration (HTTP with token cache, retry and renewal; mock that records calls); create with compensation, deactivate = disable + end sessions; `manage.py create_super_admin`; `employees` seeder (11 demo + 20 receivers); fixed `count: null` for empty paginated lists; D-033.
- 1.1 organizations backend (2026-12-18): `core/organizations` (Organization, OrgUnit tree, CostCentre, FiscalYear, OrganizationMembership), `X-Organization-Id` resolution (403 non-member, default membership, super-admin bypass), `OrgOwnedModel.organization` as a real FK with `for_org()`, endpoints `/organizations/`, `/org-units/` (+tree, move), `/cost-centres/`, `/fiscal-years/`, `/memberships/`, `/me/` organizations, `fiscal_year_for`, brand-colour contrast rule, `organizations` seeder, organization isolation harness (`backend/tests/isolation/`), D-032.

## v0.1.0 (2026-12-17): Phase 0 Foundation closed

Known gap against the milestone text: email-OTP/MFA is installed in Keycloak but not yet wired into the browser login (D-029); demo users sign in with username and password.

### Fixed (phase 0 audit and review)
- Stale idempotency claims are taken over after 5 minutes; the request hash uses the parsed body; filter errors are 400; sign-in attempts no longer touch deactivated accounts; sign-out no longer races the sign-in redirect; the password grant is off for the built-in `admin-cli` client; `seed_demo --reset` keeps demo identities; CI compose and backend jobs fixed; pre-commit installed and skips migrations.
### Added
- Documentation and prompt pack in the poc-builder structure (2026-12-16): AGENTS.md, CLAUDE.md, README, TODO, docs set
  (REQUIREMENTS, STRUCTURE, DATABASE, API, DEPLOY, MANUALS, DECISIONS, 18 module specs, CONCEPT, TRACEABILITY),
  HTML mockup with four themes and Bangla/English (`docs/mockup/theme.html`), 94 self-contained build prompts,
  Claude Code commands and review agents, pointer files for Copilot, Kilo Code and Antigravity.
- 0.1 repo scaffold (2026-12-17): `docker-compose.yml` (postgres 18, redis, keycloak 26.8.2, backend/worker/beat placeholders, frontend, nginx, mailpit), `Makefile`, `deploy/nginx/dev.conf`, `deploy/postgres/`, GitHub Actions CI with gitleaks, pre-commit gitleaks, `docs/DEPENDENCIES.md`, D-026.
- 0.2 backend skeleton (2026-12-17): Django 6.1 project (`config/`), `core/common` (UUIDv7 base models, error envelope, pagination, whitelist filters, decimal fields, idempotency, events, Fernet field, adapter registry, request id, JSON logging, health endpoints), drf-spectacular + `docs/openapi.yaml`, import-linter contract, gunicorn backend image, `make check` runs ruff/black/mypy/import-linter/pytest, D-027, D-028.
- 0.3 Keycloak identity (2026-12-17): `deploy/keycloak/` (Dockerfile, realm `smart-inventory` as code with clients `si-web`/`si-api`/`si-admin`, brute-force and password policy, pinned email-OTP extension, `spectrum` login theme), `core/accounts` (`User`, RS256 JWT authentication against cached JWKS, just-in-time provisioning, `GET /api/v1/me/`), reusable JWT test helpers, authorization-matrix suite, Keycloak check in `/api/health/ready`, D-029.
- 0.4 frontend shell (2026-12-17): Vite 8 + React 19 + TypeScript strict app with the mockup's app shell (grouped sidebar, theme switcher pinned at the bottom, header with organization placeholder, search, EN/বাং toggle, notifications, user menu, 360 px drawer), four themes (Classic, Light, Dark, Green) on Ant Design 6 CSS variables with brand-colour contrast check, OIDC Authorization Code + PKCE with tokens in memory only, API client (bearer, language, organization, idempotency key, error envelope), i18next en/bn with parity check and Bangla digits, bundled Inter and Noto Sans Bengali fonts, lazy routes with 404/error pages, Vitest/MSW and Playwright smoke tests, D-030.
- 0.5 background jobs and seeding (2026-12-17): real Celery worker and beat (healthchecks), `BaseTask` conventions (JSON logs, retries, SYSTEM actor), nightly purge of expired idempotency keys (Asia/Dhaka), `seed_demo` framework (`--profile`, `--only`, `--reset`) with the 12 demo users created in Keycloak through the Admin API adapter, SMTP email settings from the environment with a Mailpit integration test, Playwright specs for seeded users, pre-commit hooks for ruff, black, prettier and eslint, README quick start, D-031. Realm: `si-admin` gets the `roles` and `kc-admin-api` scopes.
### Changed
- Replaces the earlier prompt pack (P0.1–P13.1) and the earlier Codex-built system, which is kept only as a read-only reference (D-025).
### Fixed

<!--
## v0.1.0 (YYYY-MM-DD)
### Added
- ...
-->
