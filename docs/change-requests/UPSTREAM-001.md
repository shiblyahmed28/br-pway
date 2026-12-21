# UPSTREAM-001: Let an edition replace the app shell and default theme

| Field | Value |
|-------|-------|
| Requested by | BR build, prompt 0.2 |
| Date | 2026-12-21 |
| Status | done: implemented as SI CR-107 on branch `cr/107-edition-hooks` (commit 3b2a48d, not yet merged into SI master), merged here |
| Target | Smart Inventory, then `git merge upstream/master` here |

## Why BR cannot do it alone
Prompt 0.2 must route all authenticated pages through `BrShell` and make the Bangla `br-gov` look the default for the BR organisation. SI's frontend has no hook for either, and AGENTS.md forbids editing core files here:
- `frontend/src/routes/router.tsx` hard-codes `<AppShell />` as the layout of the authenticated routes.
- `frontend/src/main.tsx` imports `@/theme/fonts.css` and `@/i18n`; `i18n/index.ts` has a fixed namespace list (BR avoids this one with `addResourceBundle`).
- `ThemeProvider` has a closed theme list (`classic | light | dark | green`); BR avoids this by wrapping its own `ConfigProvider` inside `BrShell`.
- The default language is `en` in `i18n/index.ts` (`initialLanguage`), so the BR organisation opens in English until a preference is saved.
- `deploy/keycloak/Dockerfile` copies only the `spectrum` theme and `realm-export.json` sets `"loginTheme": "spectrum"`.

## Requested change (smallest useful)
1. **Shell slot.** In `router.tsx`, read the layout from a small module `frontend/src/editions/index.ts` that exports `Shell` (default `AppShell`). BR replaces nothing in core: the merge driver keeps BR's own `editions/` file. Alternative: choose by `import.meta.env.VITE_EDITION === 'br'`.
2. **Default language.** `initialLanguage()` falls back to `import.meta.env.VITE_DEFAULT_LANG ?? 'en'`.
3. **Keycloak theme.** Dockerfile `COPY` of every folder under `deploy/keycloak/extra-themes/` and a realm setting for `loginTheme` taken from an env var at import time.

## Impact
Low. Three small, generic edits; default behaviour for plain Smart Inventory is unchanged.

## 4. Authorization matrix must accept edition routes (blocks every BR endpoint)
Core's `backend/tests/authz/test_authorization_matrix.py` (`EXPECTED`) and `test_role_matrix.py` (`REQUIRES`) assert that the set of `api/v1/` routes equals a hard-coded table. Any BR route, starting with `api/v1/br/config/`, makes three tests fail:
- `test_authorization_matrix.py::test_every_api_route_is_in_the_matrix`
- `test_authorization_matrix.py::test_authenticated_without_permissions[api/v1/br/config/-]`
- `test_role_matrix.py::test_every_route_is_in_the_table`

BR may not edit those files. Requested: let an edition contribute rows (for example `tests/authz/edition_matrix.py` merged into both tables, kept by the merge driver), or exclude `api/v1/br/` from the equality check and run BR's own matrix test in `backend/apps/br_*/tests`. Until then BR cannot get `make test` green with any endpoint.
Proposed rows for 0.2: `api/v1/br/config/`: GET allowed for any authenticated user (200), other methods 405.
Status: BR's own tests for this endpoint pass (authenticated 200, anonymous 401, payload has no office data); 814 other authz tests pass.

## Resolution (2026-12-21)
Built in the local Smart Inventory repo as **CR-107** (branch `cr/107-edition-hooks`):
1. `frontend/src/editions/index.ts` exports `Shell`; `router.tsx` uses it. BR replaces the file with `BrShell`.
2. `VITE_DEFAULT_LANG` (build arg, compose default `en`) is the fallback in `i18n/index.ts`.
3. `deploy/keycloak/extra-themes/` is copied into the image; the realm's `loginTheme` is `${KC_LOGIN_THEME:spectrum}` (compose passes `KC_LOGIN_THEME`). BR's theme is `extra-themes/br-gov`.
4. The two authz test files merge optional `tests/authz/edition_matrix.py` rows. BR's file lists `api/v1/br/config/`.
BR got it through `upstream` = `../smart-inventory`, `git merge upstream/cr/107-edition-hooks`. `.gitattributes` keeps BR's `editions/` and `edition_matrix.py`.
Not verified: the Keycloak `${KC_LOGIN_THEME:spectrum}` placeholder in a real realm import (needs a Keycloak run).
