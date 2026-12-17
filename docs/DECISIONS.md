# Decisions: Smart Inventory

Why things are the way they are. Add a new entry for any choice of library, pattern or trade-off, or any departure
from the standard or from `docs/CONCEPT.md`. Never delete an entry. Mark it superseded instead.

## Template
```
### D-NNN: <title>  (YYYY-MM-DD) · Status: accepted | superseded by D-NNN
Context: <what problem or choice>
Decision: <what we chose>
Why: <reasons, alternatives rejected>
Consequences: <what this means for later work>
```

---

### D-001: Standard stack and structure  (2026-12-16) · Status: accepted
Context: The product must grow phase by phase without a rebuild, and must be workable by Claude Code, other AI agents and human developers.
Decision: Django + DRF, React (Vite, TypeScript), PostgreSQL, Docker Compose, VM + Nginx. Modular apps, a service layer, mock adapters for external systems, and AGENTS.md as the single source of rules (Spectrum poc-builder standard).
Why: A consistent structure across all Spectrum systems; the team's main stack; easy for AI agents to follow.
Consequences: Any departure needs a new D-entry.

### D-002: One installation per client, several organizations inside  (2026-12-15) · Status: accepted
Decision: Each client (e.g. a government body or a group of companies) gets its own installation on its own server. One installation can hold several **organizations** (companies of a group, or zones/divisions of a large body if they choose). Every business table has `organization_id`; users belong to organizations through `organization_memberships`; the UI has an organization switcher (1.1). Data never crosses organizations except in reports explicitly authorised for group-level roles. CONCEPT §6 ("one org now, multi-org later") is satisfied early because the cost is low at the start and very high later. Concept "Phase 10 — Multi-Organization" becomes cross-organization features (consolidated reports, shared catalogue), not the data model.

### D-003: Stack versions (verified Dec 2026)  (2026-12-15) · Status: accepted
Decision: Python 3.13, Django 6.1 (6.2 LTS due April 2027 → upgrade sub-phase 14.5), DRF, PostgreSQL 18 (UUIDv7 native; PG 19 not adopted until it has a minor release and our deps support it), Redis 7, Celery 5, Node 26 LTS for builds, React 19.x, Vite 8, Ant Design 6, TanStack Query 5, Keycloak 26.x.

### D-004: Keycloak for authentication, the app for authorization  (2026-12-15) · Status: accepted
Decision: Keycloak handles login (username **or** email), password policy, reset, brute-force lockout, MFA (TOTP, recovery codes, passkeys; email OTP via the pinned community extension `for-keycloak/email-otp-authenticator`, reviewed and version-pinned), sessions, optional AD/LDAP federation. The SPA uses OIDC Authorization Code + PKCE. DRF validates JWT access tokens against Keycloak JWKS (issuer, audience, expiry). Users are provisioned just-in-time on first login and linked by Keycloak `sub`. Roles, permissions and warehouse scope live in **our** database — Keycloak roles are not used for business authorization. User create/disable/reset/force-logout from our admin UI calls the Keycloak Admin API through a service account. Login history comes from Keycloak events (pulled by a Celery task) plus our own API session records.

### D-005: Ledger-driven inventory with a single posting path  (2026-12-15) · Status: accepted
Decision: `InventoryTransaction` (document header) → `InventoryMovement` (immutable ledger lines) → `InventoryBalance` (projection: on_hand, reserved per org/warehouse/location/item/lot/unit/status) → `ItemValuation` / cost layers. Only `post_transaction()` writes these tables. Postgres trigger `prevent_mutation()` blocks UPDATE/DELETE on movements and posted transactions. CHECK constraints: `on_hand >= 0` (unless the negative-stock setting is on for that warehouse — then a separate code path, still audited), `reserved >= 0`, `reserved <= on_hand`.

### D-006: Concurrency and idempotency  (2026-12-15) · Status: accepted
Decision: Posting locks balance rows with `SELECT … FOR UPDATE` in a deterministic order (warehouse, location, item, lot, unit, status) to prevent deadlocks; creates missing balance rows with `INSERT … ON CONFLICT DO NOTHING` first. Every mutating inventory/workflow endpoint requires an `Idempotency-Key` header; the key + request hash is stored for 7 days; replay returns the original response; same key + different body → 409.

### D-007: Valuation  (2026-12-15) · Status: accepted
Decision: Methods: **Weighted Average** (default; equals the railway "book average rate"), **FIFO**, and **Specific Identification** (serialized/lot items only). One method per organization, chosen at setup, locked after the first posting (changing it later requires a documented re-valuation procedure, out of scope). Values NUMERIC(20,6); unit cost recomputed on every receipt; issues valued at current average (WA) or consumed layers (FIFO).

### D-008: Authorization model  (2026-12-15) · Status: accepted
Decision: Permission catalogue (code-defined, seeded) → Roles (org-defined, editable) carrying permissions **and a default warehouse scope** (CONCEPT §13–§14: "Role → Warehouse Scope" is the main mechanism, table `role_warehouse_scopes`) → **Role assignments** that either `INHERIT` the role's scope or override it with `ORGANIZATION` (all warehouses), `ORG_UNIT` (warehouses under a unit), or `WAREHOUSES` (explicit list) — this is the "user-specific override" extension the concept anticipates, and it lets one generic role "Store Keeper" be given to Abul for WH-A and to Hossain for WH-B. A user may hold several roles, several in the same warehouse. Effective access = union. One function `rbac.selectors.effective_scope(user, permission)` feeds API querysets, reports, dashboards, exports, search and Celery jobs. Users can never grant permissions or scopes they do not hold. No hard-coded "incharge" fields: warehouse teams are derived from role assignments.

### D-009: Configuration-only customization  (2026-12-15) · Status: accepted
Decision: Per-client variation only through: settings registry (System → Organization → Warehouse → Item hierarchy), custom field definitions, terminology overrides (bn/en), approval chain definitions, number series, print templates, module/feature flags, industry profiles (generic company, government office). No per-client code, no plugins in v1. See `docs/modules/settings_registry.md` (customization mechanisms).

### D-010: UI kit and themes  (2026-12-15) · Status: accepted
Decision: Ant Design 6 in CSS-variables mode with a token layer. Built-in themes: **Classic** (Spectrum brand, default), **Light**, **Dark**, **Green**. Organization may set a brand primary colour and logo; users may pick theme, primary, background and text colours (contrast checked ≥ 4.5:1, otherwise rejected with a message). Switcher at the bottom of the sidebar. Resolves CONCEPT §65 naming (Spectrum/Default/Light/Dark) with the owner's choice (Classic/Light/Dark/Green): "Classic" = the concept's "Spectrum" theme.

### D-011: Background jobs  (2026-12-15) · Status: accepted
Decision: Celery for: emails, notification fan-out, report generation (> 5,000 rows or any PDF > 20 pages), imports, monthly snapshots, Keycloak event sync, reorder scans, webhook delivery. Beat for schedules. Every job is idempotent and scope-aware (runs "as" the requesting user or as a system principal with an explicit scope).

### D-012: Files  (2026-12-15) · Status: accepted
Decision: Local Docker volume by default, S3-compatible (MinIO) optional through Django storages. Downloads through signed, short-lived, scope-checked URLs only. Allowed types and max size are settings. Virus scanning hook (ClamAV) optional in 14.2.

### D-013: PDF and Excel  (2026-12-15) · Status: accepted
Decision: WeasyPrint with bundled fonts (Noto Sans Bengali / Noto Serif Bengali / Noto Sans) — no web fonts from the internet. openpyxl for XLSX. CSV is UTF-8 with BOM (Excel-friendly Bangla). Column selection drives all three.

### D-014: Email  (2026-12-15) · Status: accepted
Decision: SMTP settings in Master Settings (encrypted, write-only password), env fallback. Dev uses Mailpit. Demo/default sender `admin.support.0000@gmail.com` (Gmail app password in `.env` only); administrator copy the owner's address from `ADMIN_NOTIFICATION_EMAIL` (set by the human in `.env`, not in the repo) added as BCC to system-level notifications by default (setting, can be changed). "Send test email" button in settings.

### D-015: Numbering  (2026-12-15) · Status: accepted
Decision: Business numbers (`REQ-2026-000123`, `GRN-…`, OID `INV-2026-000001`) from a `number_series` table per organization + document type + fiscal year, allocated inside the posting transaction with a row lock (gap-free for posted documents; drafts use a temporary number). Format template is a setting.

### D-016: Hardware later, abstraction early  (2026-12-15) · Status: accepted
Decision: `InventoryIdentifier` (BARCODE/QR/RFID/BLUETOOTH/OTHER) exists from 5.4. Device → adapter → hardware event → business event layering arrives in 16.x with mock adapters; nothing before 16.x depends on hardware.

### D-017: AI  (2026-12-15) · Status: accepted
Decision: phase 15 only. Step 1 statistics (moving averages, Croston for intermittent demand, ABC/XYZ, z-score anomalies). Step 2 optional local LLM through Ollama (small Qwen, CPU, step up to ~8–9B only if eval needs it) that answers questions using whitelisted, scope-filtered read-only tools. Behind a feature flag; never writes.

### D-018: Scanning clients  (2026-12-15) · Status: accepted
Decision: Mobile-friendly PWA screens. USB/Bluetooth scanners in keyboard (HID) mode; phone camera via `BarcodeDetector` with `@zxing/browser` fallback. Native Flutter app is a later product, not in this plan.

### D-019: Git policy during and after the build  (2026-12-16) · Status: accepted
Context: The DSCC method uses master-only commits; the poc-builder standard uses a branch per task.
Decision: During the build (phases 0–8, up to v1.0.0) commit to `master` only, one commit per sub-phase (`feat(<module>): <id> …`, footer `Refs: <id>`), tag `phase-<n>` at each phase close and release tags at milestones. After v1.0.0, change requests use `cr/NNN-<slug>` and bugs use `fix/NNN-<slug>`, merged into `master` when tests pass; phase sub-phases continue on `master`.
Why: Linear history is easiest for an AI agent to resume during the build; branches isolate client changes once real users exist.
Consequences: `/start-task` commits to master; `/change-request` and `/fix-bug` create branches. No force push, no history rewrite, no tag deletion.

### D-020: Procurement-lite, outbound, custody, accounting export  (2026-12-15) · Status: accepted
Decision: In scope: purchase requisition, purchase order (with versions), goods receipt against PO with inspection, supplier returns; outbound dispatch orders with pick/pack/challan/proof of delivery (no invoicing); custody of returnable items issued to people; accounting **export only** (journal file for Tally / iBAS++). Out of scope: tendering (e-GP handles it for public bodies — we store the e-GP reference), invoicing, payments, general ledger, HR, payroll.

### D-021: Bangladesh Railway is a separate project  (2026-12-16) · Status: accepted
Context: Bangladesh Railway is a likely client, but no BR documents are available and the owner wants the generic product finished first.
Decision: This repository builds the generic product only. A Bangladesh Railway edition will be a separate development later, starting from this product (its industry-profile mechanism, `legacy_code` for price-list numbers, condemnation, Requisition & Issue Note-style templates).
Why: Keeps the product generic and avoids guessing BR rules.
Consequences: No BR-specific profile, terminology or reports in this pack; the generic `government_office` profile covers government-style procedures.

### D-022: Ledger table size  (2026-12-15) · Status: accepted
Decision: No partitioning in v1. BRIN index on `posted_at`, B-tree on (org, item, warehouse, posted_at). Re-evaluate in 14.1 with 5M+ seeded rows; partition by year only if p95 targets fail.

### D-023: Repository layout and documentation set  (2026-12-16) · Status: accepted
Context: The first prompt pack used root-level docs and DSCC naming; the owner's poc-builder standard defines the doc set and layout.
Decision: poc-builder layout. Platform apps in `backend/core/<app>/` (organizations, accounts, rbac, audit, files, settings_registry, notifications, common); business apps in `backend/apps/<app>/`; one frontend feature folder per app with the same name. Docs: REQUIREMENTS, STRUCTURE, DATABASE, API, DEPLOY, MANUALS, DECISIONS, modules/, change-requests/, prompts/, mockup/, images/, plus `CONCEPT.md` (original concept) and `TRACEABILITY.md` (concept section → sub-phase). CONCEPT §108's suggested `odc/` tree is covered by this set (allowed by §108).
Why: Same structure as every Spectrum PoC; `core/` can be extracted for reuse (phase 17).
Consequences: Prompts are named `docs/prompts/phase-XX-YY-<slug>.md` and are self-contained.

### D-024: Multi-tool compatibility  (2026-12-16) · Status: accepted
Decision: AGENTS.md is the only rule file. CLAUDE.md imports it (`@AGENTS.md`). One-line pointer files: `.github/copilot-instructions.md`, `.kilocode/rules/agents.md`, `.agent/rules/agents.md` (Antigravity). Codex reads AGENTS.md natively.
Consequences: Never copy rules into pointer files.

### D-025: Lessons from the earlier build  (2026-12-16) · Status: accepted
Context: The earlier Codex/free-model build ("smart-inventory-complete-sso") had 99 models in one app, a single-file UI, committed secrets, a borrowed Keycloak with password grant and `*` origins, committed build output, and thin per-phase tests.
Decision: Rebuild from scratch. Enforce: one module = one app = one feature folder (import-linter), views stay thin, gitleaks in CI and pre-commit, own Keycloak realm with PKCE only and explicit origins, `.gitignore` for build output and caches, evidence per acceptance criterion. The old code stays outside git as `smart-inventory-legacy/`, read-only reference.
Why: The breadth was fine; the shape made changes risky.
Consequences: Agents may read legacy code for ideas (table list, QA plans, AI action-proposal pattern) but never copy files wholesale.

### D-026: Package tools and dev-stack choices from 0.1  (2026-12-17) · Status: accepted
Context: Sub-phase 0.1 needs a package manager per language and concrete scaffold choices.
Decision: **uv** for Python and **pnpm** for JavaScript (pnpm installed with `npm i -g pnpm`; corepack needs root on some hosts). Images are pinned: `postgres:18`, `redis:7.4-alpine`, `quay.io/keycloak/keycloak:26.8.2`, `nginx:1.28-alpine`, `axllent/mailpit:v1.34.0`, `python:3.13-slim`, `node:26-alpine`. Host ports are bound to `127.0.0.1` and default to 8080 (app), 8081 (Keycloak), 8025 (Mailpit), 5432 (Postgres). They can be moved with `NGINX_HOST_PORT`, `KEYCLOAK_HOST_PORT`, `MAILPIT_HOST_PORT`, `POSTGRES_HOST_PORT` in `.env` when a developer machine already uses them. Compose has no password defaults: it fails fast if `.env` lacks them. Postgres creates a separate `keycloak` role and database from `deploy/postgres/init.sql` (via `00-init.sh`). `backend`, `worker`, `beat` are placeholder processes until 0.2/0.5; `frontend` serves a placeholder page until 0.4.
Why: One tool per language keeps lockfiles and CI simple; configurable ports avoid clashes on shared dev machines without editing tracked files.
Consequences: Real Django/Celery/Vite replace the placeholders in 0.2, 0.5 and 0.4. Dependencies are listed in `docs/DEPENDENCIES.md`.

### D-027: Backend dependencies and test/runtime layout  (2026-12-17) · Status: accepted
Context: 0.2 adds the Django project; AGENTS.md requires a D-entry for every dependency.
Decision: Runtime: Django 6.1, DRF, drf-spectacular (+ `drf-spectacular-sidecar` so Swagger UI needs no CDN), django-environ, psycopg 3, redis, celery, cryptography (Fernet), gunicorn. Dev: pytest, pytest-django, factory-boy, ruff, black, mypy + django-stubs + djangorestframework-stubs, import-linter. Line length 120. Lint/type/import checks run on the host with `uv run`; **pytest runs in the backend container** (`make test`, `make check`) because it needs the compose Postgres and Redis; the source is bind-mounted in dev so no rebuild is needed. The Dockerfile has a `dev` target (compose) and a `prod` target (used from 8.7). pytest is forced to `config.settings.test` with `--ds` because the container sets `DJANGO_SETTINGS_MODULE`.
Why: One database (real PostgreSQL 18, needed for `uuidv7()`), identical to production; no SQLite shortcuts.
Consequences: `make check` starts postgres and redis. psycopg is LGPL (dynamically linked, unmodified).

### D-029: Keycloak image, pinned extension and token validation  (2026-12-17) · Status: accepted
Context: 0.3 makes Keycloak the identity provider; the prompt requires human approval of the email-OTP extension.
Decision: (1) **Extension** `for-keycloak/email-otp-authenticator` release `v1.8.1` (published 2026-10-14, Unlicense), file `email-otp-authenticator-v1.8.1-kc-26.8.1.jar`, **SHA-256 `8013758fe4f24dfb561d57f83c0853387fb18c9b35925c77fb60ccd9af7cedea`**, approved by the owner on 2026-12-17. The jar is committed in `deploy/keycloak/providers/` with `SHA256SUMS`; the Dockerfile verifies it in a build stage (air-gapped builds work; a changed file fails the build). It is built for Keycloak 26.8.1 and loads on 26.8.2 (checked: `email-otp-form` appears in the server info). It is installed but **not yet wired into the browser flow**: wiring it changes the login for every user, so it becomes a per-organization choice in a later sub-phase. (2) Keycloak runs from `deploy/keycloak/Dockerfile` with feature `recovery-codes`; the realm is code (`realm-export.json`, `${...}` placeholders, no secrets) and imports on first start only. (3) **PyJWT[crypto]** validates tokens: RS256 only (rules out `none` and HS256 confusion), `iss`, `aud=si-api`, `exp`, `nbf`, required claims, 30 s leeway; JWKS cached 10 min through `PyJWKClient`. Keycloak being unreachable is 503, not 401. (4) Clients: `si-web` public with PKCE S256 and no direct grants, explicit redirect URIs and origins (never `*`); `si-api` audience only; `si-admin` service account. (5) Login theme `spectrum` extends `keycloak.v2` with the Classic tokens, system fonts (no CDN), `en`/`bn` messages.
Why: Keeps the human-approved supply chain pinned and verifiable, and fails closed on any token doubt.
Consequences: Upgrading the jar needs a new approval and a new D-entry. `/api/health/ready` now includes the Keycloak JWKS check.

### D-042: Admin screens (2.4)  (2026-12-18) · Status: accepted
Context: 2.4 puts screens on the 2.1–2.3 backends and needed a few small backend additions to do it.
Decision: (1) A 401 on a call made with a token (the session was ended elsewhere) makes `AuthProvider` drop the token and sign in again; a second 401 within 15 s of the last one shows the error page instead of redirecting, so a broken server cannot loop. (2) Audit, login and session lists are cursor paginated in the API, so the screens use "Load more" (`useCursorList`), not page numbers. (3) The terminology overlay edits the loaded i18n resources: it replaces only labels that exist, remembers the product's text and restores it when an override is removed or the organization changes. (4) `GET /display-settings/` (member) exposes only `org.date_format` and `org.bangla_digits`; the rest of the registry stays behind `settings.config.view`. (5) The logo lives in the files app: `GET/PUT/DELETE /organization-logo/`; `logo_path` holds the attachment id; PNG, JPEG, WebP only (no SVG, which can carry script); the image is returned through the API with the bearer token instead of a signed link, because every member needs it, not only holders of `files.attachment.view`. (6) `POST /notification-templates/preview/` renders wording with each variable shown as `[name]`, so an admin sees the shape without real data. (7) The rules, wording and e-mail log live on one page with tabs.
Why: (1) a force logout must be visible to the person, not silent. (3) no second source of truth for labels. (4) every screen formats dates, so it cannot wait for a permission. (5) a logo is public to the organization's own members by nature. (6) real sample data would leak organization data into an editor.
Consequences: a new module's detail page adds `AuditTrail` and `AttachmentList` with its owner type. Numbering preview and history stay with 13.3.

### D-041: Notification engine (2.3)  (2026-12-18) · Status: accepted
Context: 2.3 turns domain events into messages that carry organization data out to people and, by e-mail, out of the system.
Decision: (1) Event types are declared in code with their default wording; rules, wording overrides and the delivery log are rows. (2) Administering rules, wording, the delivery log and SMTP settings needs the permission organization-wide. (3) Events about a person's own credentials or sign-ins are private: only that person can receive them. (4) Admin-written templates render in a Django engine whose only builtins are a whitelist of tags and filters. (5) Changing the host, port, security or username of saved SMTP settings requires the password to be entered again. (6) SMTP failures are reported as short codes, not as the server's text. (7) The administrator BCC is added to e-mails of event types marked as system notifications and to the test e-mail. (8) E-mail goes through stdlib `smtplib` behind the adapter: no new dependency.
Why: (2) rules and the log reach every unit. (3) D-039 (4): sign-in data of a person is not for every admin. (5) otherwise an admin could point the stored password at their own server and read it. (6) raw errors from an arbitrary host would make the test button a network probe.
Consequences: a new notifying event is one `EventTypeDef`. SMS (13.5) adds a channel and an adapter.

### D-040: Settings registry (2.2)  (2026-12-18) · Status: accepted
Context: D-009 and D-015 fix what is configurable; 2.2 decides how.
Decision: (1) Setting definitions and module flags are declared in code; only values are stored, so there is no `setting_definitions` table. (2) Permission codes are `settings.config.view` and `settings.config.manage` (the registry requires `module.resource.action`; the catalogue had two-part names). (3) Changing configuration needs the permission organization-wide; system-wide values are super admin only. (4) The API writes only the organization and system levels until items (3.2) and warehouses (4.2) exist to check a target against. (5) `{YYYY}` in a number pattern is the year the fiscal year starts in, and a pattern must contain `{FY}` or `{YYYY}`. (6) The counter of a series cannot be set through the API.
Why: (1) a table would duplicate the code and need syncing for no reader. (3) a setting affects every unit, so a unit-scoped grant must not reach it. (5) the counter restarts in July: with a calendar year, January's numbers would repeat July's. (6) lowering a counter would issue duplicate document numbers.
Consequences: later modules add `settings_defs.py` and call `next_number` inside their posting transaction. Carrying a counter over from a client's old system would need its own decision (13.3).

### D-039: Audit, sessions and attachments (2.1)  (2026-12-18) · Status: accepted
Context: 2.1 needs an audit trail that cannot silently miss entries, a way to end sessions whose access tokens are still valid, and downloads a browser can open.
Decision: (1) Services write their audit entry directly, in the same transaction as the change; the audit app does not subscribe to the events bus. (2) `audit_logs.organization_id` and `actor_id` have no DB foreign-key constraint, and the row stores `org_unit_id` for unit-scoped reads. (3) Force logout = Redis deny entry first (by `sid`, plus a per-user "issued until" mark for all sessions, kept 10 h = the realm's max session lifespan), then the Keycloak Admin API; a Keycloak failure is a 503 with access already ended. (4) Login events and sessions belong to a person; an organization admin sees them only for members who belong to no other organization and are not super admins. (5) Downloads are served by one public route that accepts only a 5-minute Django-signed token and re-checks the issuer's access on every use. (6) New dependency `maxminddb` to read an optional local GeoLite2 file (there is no stdlib reader, and lookups must work offline). User-Agent parsing and content sniffing are small in-house functions: no dependency.
Why: (1) the bus runs after commit and logs handler failures, so a subscriber could lose an entry. (2) an append-only row cannot be updated, so a constraint would block or need to follow changes to the rows it names. (3) a JWT stays valid until it expires whatever Keycloak knows. (4) invariant 11 and D-038: sign-in times and IPs of work in another organization are not this organization's data. (5) a browser link cannot send a bearer token.
Consequences: every later write service calls `core.audit.services.record`. New owner types for attachments register in `core/files/owners.py`. If the realm's `ssoSessionMaxLifespan` is raised, raise `SESSION_DENY_SECONDS` with it. `DJANGO_SECRET_KEY` must be the same in every backend process (it already is in production).

### D-038: Review fixes for phase 1: shared users, role edits, memberships  (2026-12-18) · Status: accepted
Decision: (1) Users are global, so an identity write (e-mail, name, unit, reset, deactivate, reactivate) on a person who is an active member of another organization is **super admin only** (403 `shared_user`); so is adding such a person as a member or choosing their default organization. (2) Any other identity write also needs the actor to be able to grant everything the person holds in this organization (the can't-grant guard). (3) Editing, deactivating or creating a role needs every permission of the role in a scope containing the whole reach of the role (its default and each active assignment); nobody edits a role they hold. (4) Only a super admin creates, deactivates or reactivates an organization. (5) A deactivated membership grants nothing (`effective_scope`), in a request or a job. (6) Cost centres, memberships and role assignments follow the caller's unit scope. (7) Production refuses `KEYCLOAK_ADMIN_ADAPTER=mock`. (8) `UserProfile.org_unit` stays one global value for now (a person in several organizations is rare and super-admin managed); moving it to the membership is `FUTURE(13.2)`. (9) An assignment may end in the past (it simply grants nothing). (10) Any membership elsewhere (even inactive) makes a person "shared"; membership deactivate/reactivate follow the user guards and nobody changes their own membership. (11) Creating an assignment does not check the target person's unit against the creator's scope (the can't-grant guard on the role's reach decides); revisit with 4.2.
Why: closes review blockers B1/B2 and S1–S9 of `docs/reports/review-phase-1.md`.
Consequences: a normal organization admin cannot manage a person who works in two organizations; ask a super admin.

### D-037: Phase 1 audit deferrals and the route guard  (2026-12-18) · Status: accepted
Decision: (1) Admin routes are wrapped in `RequirePermission` (a not-allowed page); the API stays the real boundary. (2) On a user's first sign-in on a browser, local choices win over the server's, and later sign-ins take the server's. (3) The organization logo upload is built with the files app in 2.1 (the field stays read-only until then). (4) Background and text colour choices and density styling in Preferences are not built: they stay stored and synced, and are styled when a client asks (TBD, owner decides). (5) Warehouse-scope containment in the can't-grant guard is closed in 4.2.
Why: closes the open items of the phase 1 audit without building later sub-phases early.
Consequences: 2.1 must pick up the logo upload; `.env.example` still needs `KEYCLOAK_ADMIN_ADAPTER`, `SEED_DEMO_PASSWORD`, `MAILPIT_API_URL` (human-only, the agent cannot read or edit `.env*`).

### D-036: Screens for organization, users, roles (1.5)  (2026-12-18) · Status: accepted
Decision: (1) Forms use Ant Design `Form` rules plus the server's field errors (`applyServerErrors`); **no zod** (the prompt names it) because the server already validates every field with bilingual messages and a second schema per form would drift: no new dependency. (2) Dates use `<input type="date">` (no dayjs: it is only a transitive dependency). (3) The active organization lives in `api/organization.ts` (localStorage `si-org`) and is part of every list's query key and of the `/me/` key, so switching never shows another organization's cached rows. (4) Preferences: the server is the source of truth; on a user's first sign-in in a browser the browser's own theme, language and colour are sent up once (flag `si-prefs-synced:<user id>`). (5) Modals mount only while open (fresh form state, no state-in-effect). (6) The Keycloak admin adapter sends `X-Forwarded-Proto/Host/Port` taken from `KEYCLOAK_PUBLIC_URL`, so links in Keycloak e-mails (set password) point to the address the browser uses, not to `keycloak:8080`. (7) Users get a `?role=` filter (selector `user_ids_with_role`).
Why: the e-mail link in the end-to-end flow was unusable from a browser without (6); (1)–(5) keep the screens small and testable.
Consequences: when a feature needs a date picker or client-side schema validation later, decide it then. Dev stack e-mails keep working with any `NGINX_HOST_PORT`.

### D-035: Enforcement layer (1.4)  (2026-12-18) · Status: accepted
Decision: (1) One DRF class, `RequiresPermission`, driven by `required_permission` (code or per-action dict), fail closed; it also resolves the organization, so the organization check and the permission check cannot be separated. (2) Scope is applied to querysets (`ScopedQuerysetMixin.scope_field`), never in views, and an out-of-scope object is a 404; the permission itself decides 403. (3) Reading the organization structure (units, tree, cost centres, fiscal years) is allowed to every member: pickers on every screen need it and it holds no business data. (4) `/organizations/` is the one endpoint that does not use the header: reads are by membership, changes need `orgs.organization.manage` in the object's organization, creation is super-admin only. (5) A startup system check fails for any API view without a permission. (6) Employees get their own codes `users.employee.view/manage` (receivers are not users). (7) Role editing has the same can't-grant rule as assignments. (8) `core.organizations` now imports `core.rbac.api.permissions` (the enforcement layer sits below every API app in practice; there is no import-linter contract between them).
Why: One place decides access; adding an endpoint without a permission fails at startup, not in review.
Consequences: every new API view declares `required_permission` (or `IsAuthenticatedUser` for own-data endpoints) and its codes go into `docs/API.md` and the role matrix tables.

### D-034: RBAC engine shape (1.3)  (2026-12-18) · Status: accepted
Decision: (1) Permission codes are registered in code (`<app>/permissions.py`) and mirrored to a table; a removed code is deactivated. (2) `effective_scope` returns a `Scope` (`granted`, `everything`, org-unit ids, warehouse ids) so "no permission" (403) and "outside scope" (404) are distinguishable; a WAREHOUSES scope holds the permission with an empty list until 4.2. (3) The whole permission map of a (user, organization) is cached in Redis under a per-organization version token plus the calendar day; every change replaces the token (immediately and after commit), the unit-tree change reaches rbac through the `organizations.org_unit.changed` event. Redis is now also the Django cache (`CACHES`; locmem in tests). (4) The can't-grant guard uses effective access, applies to assign, edit and revoke, and never binds a super admin; nobody (super admin included) edits their own assignments. (5) A role with scope type ORG_UNIT may have no default unit; each assignment then names one. (6) Seeded roles are editable copies; the seeder tops up permissions registered later only while `is_customized` is false. (7) The accounts seeder now creates the local rows of the demo users (with the Keycloak id from the adapter) so memberships and assignments can be seeded; this replaces "rows appear at first sign-in" for demo users only.
Why: One engine for every later module; changes must be visible on the next request without querying four tables per call.
Consequences: later modules call `effective_scope` and register their codes; 1.4 adds the DRF layer on top.

### D-033: User administration through Keycloak (1.2)  (2026-12-18) · Status: accepted
Decision: (1) Keycloak first, local rows second: the Keycloak id is stored as `keycloak_sub`, so the user's first token matches the existing row; if the local part fails, `delete_user_by_id` removes the Keycloak user (a failed compensation is logged, the original error is raised). (2) Users are created without a password; Keycloak e-mails an UPDATE_PASSWORD link. The only password ever sent to Keycloak is the temporary one of `create_super_admin`, which forces a change and is printed once. (3) Admin changes call Keycloak inside the DB transaction, so a Keycloak refusal rolls the local change back (update, deactivate, reactivate). (4) `is_active` is global to the person; per-organization removal is a membership change. (5) The employee link is `Employee.user` (organization-owned) instead of `UserProfile.employee`, because a person can belong to several organizations. (6) Audit entries are `accounts.*` domain events until the audit app exists (2.1). (7) Until 1.4, user/employee writes are super-admin only (`# FUTURE(1.4)`).
Why: Keeps Keycloak the single owner of passwords and identity while the app owns authorization.
Consequences: every later admin feature that touches Keycloak goes through `KeycloakAdminAdapter` and `keycloak_errors()`; tests use `MockKeycloakAdmin.calls`.

### D-032: Organization context and tenancy plumbing (1.1)  (2026-12-18) · Status: accepted
Decision: (1) The active organization is resolved by a DRF permission class (`IsOrganizationMember`), not by middleware: only organization-scoped endpoints need it, and `/me/`, `/organizations/` and health must work for a user without a membership. (2) A super admin may name any active organization in `X-Organization-Id` but has no implicit organization (no default → 403), so a super admin never reads another organization by accident. (3) A non-member header is **403** (`organization_forbidden`), an object of another organization is **404**; an unknown organization id is also 403 so existence is not revealed. (4) `OrgOwnedModel.organization` is a real NOT NULL FK (PROTECT); `OrgOwnedQuerySet.for_org()` is the only way selectors start a query. (5) The request hash of `@idempotent` includes `X-Organization-Id`; the unique key stays (owner, key). (6) Until 1.4 writes need `is_super_admin` (`# FUTURE(1.4)`). (7) `fiscal_year_for` is a pure function of the organization's start month; the table stores the years that are actually used. (8) Demo-user memberships are not seeded in 1.1 because the local `accounts_user` rows are created at first sign-in; 1.2/1.3 link them. (9) Brand-colour contrast uses the same WCAG formula as the frontend (`core/common/colors.py`).
Why: Keeps one rule for isolation that later modules reuse through the harness.
Consequences: every new organization-owned model inherits `OrgOwnedModel`; every endpoint uses an `IsOrganizationMember`-based permission and a selector that starts at `for_org()`; `tests/isolation/harness.py::assert_isolated` is mandatory for new endpoints.

### D-031: Background jobs, seeding and the Keycloak Admin adapter (0.5)  (2026-12-17) · Status: accepted
Decision: (1) Celery app in `config/celery.py`, tasks in each app's `tasks.py` (autodiscovered), base class `core.common.tasks.BaseTask`: JSON start/finish logs, task id as request id, `acks_late`, exponential backoff with jitter for transient infrastructure errors only, actor = a user id or `SYSTEM` (`actor_id=None`); tasks take ids, never instances. Beat schedule in settings, `CELERY_TIMEZONE=Asia/Dhaka` with UTC storage. Worker health = `celery inspect ping`; beat health = pid file (it has no remote ping). (2) `seed_demo` framework (`core/common/seeding.py`): each app adds `seed.py` with `@seeder(name, order, reset)`; idempotent; `--profile demo|test|large`, `--only`, `--reset` (refused unless DEBUG; resets in reverse order). (3) **Demo users are created in Keycloak through the Admin API** behind the `keycloak_admin` adapter (`mock` / `http`, `core/accounts/adapters/`), not through the realm import, so they can be re-created and reset without touching the realm. `--reset` never deletes them (a re-created user gets a new Keycloak id and would no longer match its local row). Existing users are never changed (the realm has a password history, so re-setting the same password fails, and a person may have changed theirs). The published demo password is used only when DEBUG is on, otherwise `SEED_DEMO_PASSWORD` is required. (4) Realm fix: the `si-admin` client needs the `roles` and `kc-admin-api` client scopes, otherwise Keycloak 26.8 answers 401 on its Admin API. Realm files import once, so existing dev realms need `make down v=-v` (or add the scopes in the console). (5) Email uses Django's `EMAIL_*` settings from the environment (SMTP, Mailpit in dev); Django 6.1 marks them deprecated for 2028 in favour of `MAILERS`: moving to `MAILERS` is part of the notification engine (2.3). (6) Pre-commit runs the same commands as `make check` through `language: system` hooks (uv, pnpm) so versions cannot drift from the project's.
Why: Matches D-011 and the AGENTS.md adapter rule; keeps the realm file free of people.
Consequences: `make test` / `make check` now start Mailpit (the email test reads the message back through its API); `make e2e` reads demo credentials from `docs/MANUALS.md`; no new Python or JS dependencies.

### D-030: Frontend stack and shell choices (0.4)  (2026-12-17) · Status: accepted
Decision: Vite 8, React 19, **TypeScript 6.0** (not 7: typescript-eslint does not support 7 yet), ESLint 10 with `i18next/no-literal-string` (JSX text), Prettier, Vitest 5 + Testing Library + MSW 3, Playwright (uses the installed Chrome by default; `E2E_CHANNEL=` selects Playwright's Chromium), react-router 8 (data router, lazy routes), oidc-client-ts. **Tokens in memory only**: the OIDC user store is `InMemoryWebStorage`; only the short-lived PKCE state (no tokens) is kept in `sessionStorage` so the code exchange survives the redirect. A reload therefore signs in again through the Keycloak SSO cookie (one quick redirect); refresh uses the refresh token (no iframe). The callback route is `/signin-callback` (not under `/auth/`, which nginx sends to Keycloak). Fonts: Inter (variable) and Noto Sans Bengali (400-700) copied from the Fontsource packages into `public/fonts/` and served by nginx (SIL OFL). The shell uses the mockup's CSS structure with our CSS variables and Ant Design only for controls (Modal, Dropdown, Result, Skeleton, notification). Light theme primary `#1677FF` keeps the mockup value although its contrast on white is 3.98:1 (noted in `docs/mockup/README.md`). `make check` runs the frontend steps on the host (pnpm); `make e2e` runs Playwright against the running stack with `E2E_USER` / `E2E_PASSWORD`.
Why: Matches the mockup and the 0.4 prompt; keeps tokens out of storage that scripts can read; works air-gapped.
Consequences: Real menus and permissions replace `nav.ts` in 1.4-1.5; preferences move from localStorage to the server in 1.5; the bundle is about 960 kB (antd) and can be split later.

### D-028: Shared-core shape in 0.2  (2026-12-17) · Status: accepted
Decision: (1) `created_by`, `updated_by` and `deactivated_by` were plain UUID columns in 0.2 and became ForeignKeys to `accounts.User` in 0.3 (no concrete business table existed in between); `organization_id` stays a plain UUID until `Organization` exists (1.1). No business table exists before then, so no data migration is needed (`FUTURE(0.3)` / `FUTURE(1.1)` comments mark the spots). (2) `django.contrib.auth`, `admin` and `sessions` are not installed yet; the custom user arrives in 0.3 so `AUTH_USER_MODEL` is never swapped after a migration. (3) Idempotency keys are unique per (owner, key) with `owner = "anonymous"` until authentication exists; the organization joins the key in 1.1. Only 2xx responses are stored; any other outcome releases the key so the client can retry. (4) Error envelope adds `message_en` next to `message` and `message_bn`: `message` follows `Accept-Language`. (5) Health URLs are `/api/health/live` and `/api/health/ready` (unversioned, as in the acceptance criteria). (6) Events dispatch through `transaction.on_commit`, handlers must not raise, failures are logged. (7) Test-only models live in `core/common/tests/testapp` (installed only by `config.settings.test`; one migration added in 0.3 so the test database builds in order).
Why: Keeps 0.2 inside its "Do not touch" list (auth 0.3, organizations 1.1) without creating migrations that 0.3/1.1 would have to rewrite.
Consequences: 0.3 and 1.1 convert the placeholders; the contract tests in `core/common/tests` stay valid.

---

## Resolved ambiguities in the concept (CONCEPT §113 step 2)


| # | Concept says | Resolution |
|---|---|---|
| B1 | §6 one organization in Phase 1, multi-org later (Phase 10) | Multi-organization data model from 1.1 (D-002); Phase-10 features become cross-org reporting/shared catalogue in 13.4/17.1. |
| B2 | §7–§9 the app handles login, password reset, sessions | Keycloak does it (D-004). App shows login history, active sessions, force logout via Keycloak Admin API + its own session table. |
| B3 | §65 themes "Spectrum/Default/Light/Dark" vs owner's "Classic/Light/Green" | Four themes: Classic (= Spectrum), Light, Dark, Green (D-010). |
| B4 | §104 phase numbering 0, 1A–1E, 2–12 | Renumbered to phases 0–17 with sub-phases; mapping table in `docs/prompts/README.md`. |
| B5 | §107 release tags (v1.1 per phase) | Release tags at milestones only (D-019); every phase gets `phase-<n>`. |
| B6 | §108 suggests an `odc/` documentation tree | poc-builder doc set instead (D-023). |
| B7 | §41 valuation methods listed without default | Weighted Average default, locked after first posting (D-007). |
| B8 | §40 "negative stock prohibited by default" — can it be allowed? | Warehouse-level setting `inventory.allow_negative_stock` default false; when false, DB CHECK enforces; when true, posting writes a `NEGATIVE_STOCK` audit warning. Never allowed for serialized items. |
| B9 | §51 reservation timing | Reserve on final approval of a requisition (or on manual reservation); release on cancel/expiry/reject; consume on issue. Reservation expiry is a setting (default 7 days after collection date). |
| B10 | §52 requisition statuses vs partial issue | Statuses: DRAFT, SUBMITTED, PENDING_APPROVAL, APPROVED, PARTIALLY_ISSUED, COMPLETED, REJECTED, CANCELLED, EXPIRED. SUBMITTED is transient (enters PENDING_APPROVAL when a chain exists, APPROVED when no approval is required). |
| B11 | §53 approval types | ANY_ONE, ALL_REQUIRED, MINIMUM_N_OF_M per step; approvers by role (in scope), by named user, or by requester's org-unit head; self-approval blocked unless setting allows. |
| B12 | §54 transfer receive with discrepancy | Shortage stays IN_TRANSIT until resolved by "write-off as lost" (ADJUSTMENT with reason) or "return to source". Excess requires a separate receipt with reason. |
| B13 | §55–§56 physical audit adjustments | Variances post as AUDIT_ADJUSTMENT only after approval; counting freezes nothing by default (setting `audit.freeze_locations` optional). |
| B14 | §27 tracking mode changes | Tracking mode and base UOM are locked after the first movement of the item. |
| B15 | §29 OID format | `INV-<YYYY>-<6 digits>` per organization (setting for prefix); OID is the human ID, UUID is the key. |
| B16 | §61–§63 SMS | SMS is an adapter (13.5) with mock + Bangladeshi gateway adapters; email and in-app first. |
| B17 | §78 monthly snapshot timing | Celery beat at 00:30 Asia/Dhaka on the 1st; snapshot is immutable; re-run creates a new version only if the period was never snapshotted. |
| B18 | §83–§88 RFID/BLE in early phases? | Only the identifier abstraction and location fields arrive early (5.4); devices/events in 16.x (optional). |
| B19 | §89 external API scope | 13.1: item/master data read + write via client-credentials tokens, scoped; stock reads; no stock writes from outside except through documented document endpoints. |
| B20 | Concept has no procurement/outbound/custody/accounting | Added per owner decision (D-020) as phase 10–11 and 9.6/13.2. |
| B21 | Concept AI phase unspecific | D-017. |
| B23 | §13–§14 scope on the role vs per-user assignments (owner's examples) | Both: role has a default scope; assignment inherits or overrides (D-008). |
| B24 | §11 permission names like `STOCK_IN` | Stored as dotted codes (`inventory.stock_in.post`); the concept names are kept as aliases in the catalogue seed and shown in the UI. `DASHBOARD_VIEW` and `MANAGEMENT_DASHBOARD_VIEW` stay distinct. |
| B22 | Railway terminology and forms | Out of this product; separate BR edition later (D-021). Generic terminology overrides and print templates make it possible without code. |
