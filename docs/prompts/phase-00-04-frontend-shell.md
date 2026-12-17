# Phase 0.4: Frontend shell from the mockup, login, themes, i18n

> Smart Inventory · Phase 0 — Foundation · Previous: `phase-00-03-keycloak-identity.md` · Next: `phase-00-05-quality-seed-celery.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 0.3 is built (see `TODO.md` → Done). This step builds the React shell every later screen plugs into: layout, routing, data layer, OIDC login, Bangla/English and the four themes with the switcher at the bottom of the sidebar — all matching `docs/mockup/theme.html`.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/DECISIONS.md D-010, D-018
- docs/STRUCTURE.md (frontend folders)
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §64, §65, §66 (business background)

## Task
1. Create `frontend/` with Vite 8 + React 19 + TypeScript strict + pnpm; ESLint (incl. a no-literal-string rule for JSX text), Prettier, path alias `@/`.
2. `frontend/src/theme/`: token objects for **Classic (default), Light, Dark, Green** copied from `docs/mockup/README.md`, mapped to Ant Design 6 tokens via `ConfigProvider` (CSS variables mode, dark algorithm for Dark); organization brand colour override; `contrast.ts` (reject < 4.5:1).
3. `frontend/src/layouts/AppShell.tsx`: sidebar with grouped menu, **theme switcher pinned at the sidebar bottom**, header with menu button (< 768 px drawer), organization switcher placeholder, global search box, EN/বাং toggle, notification bell placeholder, user name + role/scope — same structure as `theme.html`.
4. `frontend/src/auth/`: oidc-client-ts Authorization Code + PKCE against `/auth/realms/smart-inventory`, tokens in memory only, silent refresh, logout via Keycloak end-session, route guard; `useCan()` stub returning false until 1.4.
5. `frontend/src/api/client.ts`: base URL, bearer token, `Accept-Language`, `X-Organization-Id` (from the org switcher, later), Idempotency-Key helper (one key per form submission, reused on retry), error-envelope parsing → antd notification in the current language. TanStack Query client.
6. `frontend/src/i18n/`: i18next with `en` and `bn` namespaces (common, menu, errors); bundle Noto Sans Bengali and Inter in `frontend/public/fonts/` (no network fonts); Bangla-digit display helper; `pnpm i18n:check` (key parity) wired into `make check`.
7. `frontend/src/routes/`: React Router with lazy routes, 404 and error pages; a placeholder Dashboard page.
8. Preferences (theme, language) kept in localStorage now (server sync in 1.5), wrapped in try/catch.
9. Vitest + Testing Library + MSW setup; Playwright config with a smoke spec: log in through Keycloak as a seeded test user, switch theme, switch language, log out.
10. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** real menus and permissions (1.4–1.5); organization switcher data (1.5); server-side preferences (1.5); PWA (7.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.

## Acceptance criteria
- [ ] Login → shell → logout works end to end through Keycloak (Playwright)
- [ ] Theme switch changes CSS variables for all four themes and survives reload
- [ ] Language toggle switches visible strings; `en` and `bn` key sets equal
- [ ] No network request for fonts (Playwright asserts)
- [ ] Tokens are not in localStorage/sessionStorage (test)
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/mockup/README.md`: note any token you had to map differently
- `docs/STRUCTURE.md`: frontend folders as built
- `TODO.md`: move "0.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(frontend): 0.4 frontend shell from the mockup, login, themes, i18n` with footer `Refs: 0.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
