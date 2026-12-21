# Phase 9.1: Mobile PWA shell and sign-in

> Phase 9 Mobile app · Branch `feat/br-9.1-mobile-shell-auth` · Next: `phase-09-02-requester-flows.md`

## Context
Installable PWA under `/m/` from the same React app: shell (green header, bottom nav), sign-in with mobile + password then OTP gate, set-password via OTP for first login (D-BR-010).

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/mobile.html (screens 1, 2)
- docs/modules/br_mobile.md
- docs/DECISIONS.md D-BR-010

## Task
1. `layouts/br/MobileShell.tsx` (status-bar-safe header, bottom nav Home/Requests/Alerts/Profile, 48 px targets); routes `/m/*` lazy-loaded.
2. Manifest + icons (from logo or placeholder), service worker for static assets (reuse SI PWA setup if present).
3. Sign-in screens: Keycloak login page styled for mobile (theme from 0.2) or direct mobile entry that redirects to Keycloak with `login_hint`; then OTP step reused from 2.2; first-time 'Set password' via OTP.
4. Role routing: requester → requester home; SSAE/SK → SSAE home; monitoring → mini dashboard; desktop users on phone see a link to `/m/`.

**UI rule:** Use `docs/mockup/mobile.html` (phone screens) and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n (Bangla wording from the mockup).

## Do not touch
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] On a phone (or Chrome device mode 360×740) sign-in works and the app installs (screenshot)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md (TC-MOBILE)
- TODO.md: move "9.1" to Done (and "9.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 9.1 Mobile PWA shell and sign-in` with footer `Refs: 9.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
