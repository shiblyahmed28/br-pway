# Phase 0.2: BR government theme and app shell

> Phase 0 Fork and brand · Branch `feat/br-0.2-br-theme-shell` · Next: `phase-00-03-br-profile.md`

## Context
The repo runs SI's UI. This step adds the `br-gov` theme and the BR shell (government strip, header, sidebar from a menu registry, A-/A/A+ text size, Bangla first) exactly like the mockup, as the default for the BR organisation.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/README.md (all)
- docs/mockup/theme.html (open in Chrome, look at header, sidebar, dashboard)
- docs/DECISIONS.md D-BR-011
- docs/upstream/SI-STRUCTURE.md (theme, layouts, i18n folders)

## Task
1. Create `frontend/src/theme/br/tokens.ts` with every token from `docs/mockup/README.md` (colours, pool colours, status colours, radius, font sizes). Create `frontend/src/theme/br/antdTheme.ts` mapping tokens to the Ant Design theme (colorPrimary #006A4E, borderRadius 12/8, fontFamily Hind Siliguri, control height 44).
2. Bundle the Hind Siliguri font locally (weights 400/500/600/700, bengali + latin subsets) via the `@fontsource/hind-siliguri` package (record a D-BR entry for the dependency). No CDN.
3. Register a theme `br-gov` through SI's theme registry (find it in `frontend/src/theme/`; if SI has no registry hook, add BR theme selection in `layouts/br/BrShell.tsx` only, without editing core files). Make it the default for the BR organisation through the SI organisation-branding setting or a BR setting `br.ui.default_theme`.
4. Create `frontend/src/layouts/br/BrShell.tsx`: government strip (দিন/তারিখ in the active language, text-size buttons that set `--fs` 13–19 px and remember it in localStorage inside try/catch), white header (logo slot from `/br/br-logo.png` with the neutral placeholder fallback from the mockup, system name বাংলায়, global search box, বাংলা/EN switch, bell with count, user chip showing name + role name), the green/red 3 px stripe, and the sidebar.
5. Create a **menu registry** `frontend/src/layouts/br/menu.ts`: entries `{key, route, icon, label_key, permission, group, badgeSource?}`. The sidebar renders only entries the user has permission for, grouped like the mockup (দৈনন্দিন কাজ, মজুদ ও রিপোর্ট, তদারকি, প্রশাসন, সহায়তা). Later prompts add entries; this prompt adds Dashboard and Help only.
6. Copy `docs/images/br-logo.png` and `docs/images/gov-emblem.png` to `frontend/public/br/` **if they exist**; otherwise keep the placeholder (never draw an imitation logo).
7. Route all authenticated BR pages through `BrShell`. Login page: restyle SI's login entry (if it is a Keycloak theme, add `deploy/br/keycloak/theme/br-gov/` matching the mockup login card and left illustration; document how to select it in the realm).
8. Default UI language Bangla for the BR organisation; Bangla digits helper `formatNumber(n, lang)` and `formatTaka(n, lang)` (lakh/crore) in `frontend/src/features/br-common/format.ts` with unit tests.
9. Add a demo role switcher bar component `DemoBar` shown only when `BR_DEMO_MODE=true` (from `/br/me/scope/` later; for now from a config endpoint `/api/v1/br/config/` that you add in `br_org` returning `{demo_mode, default_lang, logo_url}`).

**UI rule:** Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n files `frontend/src/i18n/{bn,en}/br-*.json` (Bangla wording from the mockup).

## Do not touch
- Do not edit SI's existing theme files or layout components; add new files only.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] With the BR org, the app opens in Bangla with the BR header/sidebar matching the mockup (screenshot in report)
- [ ] বাংলা/EN switch changes all shell text; numbers show Bangla digits in Bangla
- [ ] A-/A/A+ changes text size and survives reload
- [ ] Missing logo file shows the placeholder, no broken image
- [ ] Vitest tests for format helpers and menu filtering by permission pass
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/DECISIONS.md (font package)
- docs/mockup/README.md only if a token had to change (it should not)
- TODO.md: move "0.2" to Done (and "0.3" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 0.2 BR government theme and app shell` with footer `Refs: 0.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
