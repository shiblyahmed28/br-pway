# Phase 0.1: Create the BR repo from Smart Inventory

> Phase 0 Fork and brand · Branch `feat/br-0.1-fork-repo` · Next: `phase-00-02-br-theme-shell.md` · ★ use your strongest model and review carefully

## Context
Smart Inventory (SI) has been built up to its phase 9 tag. This step creates the BR edition repo from that tag, keeps SI as `upstream`, and lays the BR documentation pack (this folder) over it without breaking SI.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/DECISIONS.md (D-BR-001, D-BR-002)
- docs/DEPLOY.md

## Task
1. Ask the human for: the SI repo URL, the SI tag to start from (the tag after SI phase 9), and the new BR repo URL. Do nothing until you have them.
2. Clone SI at that tag into `br-pway-mms/`; `git remote rename origin upstream`; add the BR remote as `origin`; create branch `master` from the tag.
3. Move SI's own root docs that the BR pack replaces into `docs/upstream/` with an `SI-` prefix: `AGENTS.md → docs/upstream/SI-AGENTS.md`, `README.md → SI-README.md`, `docs/STRUCTURE.md → SI-STRUCTURE.md`, `docs/DATABASE.md → SI-DATABASE.md`, `docs/API.md → SI-API.md`, `docs/DEPLOY.md → SI-DEPLOY.md`, `docs/DECISIONS.md → SI-DECISIONS.md`, `docs/MANUALS.md → SI-MANUALS.md`, `docs/REQUIREMENTS.md → SI-REQUIREMENTS.md`, `TODO.md → SI-TODO.md`, `CHANGELOG.md → SI-CHANGELOG.md`, `docs/prompts/ → docs/upstream/si-prompts/`, `docs/modules/*.md → docs/upstream/si-modules/`.
4. Copy this BR pack over the repo root: `AGENTS.md`, `CLAUDE.md`, `README.md`, `TODO.md`, `CHANGELOG.md`, `.claude/`, `.github/copilot-instructions.md`, `.kilocode/`, `.agent/`, `docs/` (all). Before copying, move SI's `docs/mockup/` to `docs/upstream/si-mockup/`; the BR mockup replaces it.
5. Copy `.gitattributes.br` from the pack to `.gitattributes` (append if SI has one). Run `git config merge.ours.driver true` and document it in `docs/DEPLOY.md` (one-time per clone).
6. Create `deploy/br/br.mk` with targets `seed-br`, `seed-br-reset`, `sync-upstream-docs` (copies the current upstream versions of the files listed in step 3 into `docs/upstream/` using `git show upstream/master:<path>`). Add one line `include deploy/br/br.mk` at the end of the root `Makefile`.
7. Append to `.gitignore`: `deploy/br/maps/*.pmtiles`, `deploy/br/maps/bin/`.
8. Create empty Django apps (startapp layout: apps.py, models.py, services.py, selectors.py, serializers.py, views.py, urls.py, admin.py, tests/__init__.py, migrations/__init__.py) for `br_org`, `br_comms`, `br_items`, `br_store`, `br_transfer`, `br_purchase`, `br_reports`, `br_dash`, `br_map` under `backend/apps/`. Register them through a new settings module `backend/config/settings/br.py` (`BR_APPS = [...]`, appended to `INSTALLED_APPS` by importing it at the end of `base.py` with one line `from .br import *  # BR edition`). Mount `apps.br_urls` (new file `backend/apps/br_urls.py` including each app's `urls.py`) at `/api/v1/br/` with one line in `config/urls.py`.
9. Create empty frontend folders with an `index.ts` each: `frontend/src/features/br-{org,comms,items,store,transfer,purchase,reports,dash,map,mobile}/`, `frontend/src/theme/br/`, `frontend/src/layouts/br/`, `frontend/src/i18n/bn/br-common.json`, `frontend/src/i18n/en/br-common.json`.
10. Append `.env.br.example` from the pack to `.env.example`, then delete `.env.br.example` and `.gitattributes.br`.
11. Run `make up && make migrate && make test`. Everything that passed in SI must still pass.
12. Commit: `chore(br): fork Smart Inventory <tag> and add BR pack`. Tag `br-0.1`.

## Do not touch
- Do not change any SI code in `backend/core/`, existing `backend/apps/`, or existing `frontend/src/` files except the three one-line include/import additions named above.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] `git remote -v` shows `upstream` (SI) and `origin` (BR)
- [ ] `docs/upstream/SI-AGENTS.md` exists and `AGENTS.md` is the BR version
- [ ] `git check-attr merge AGENTS.md` prints `merge: ours`
- [ ] `make sync-upstream-docs` runs without error
- [ ] All 9 `br_*` apps load (`python manage.py check`) and `/api/v1/br/` returns 404 JSON (no routes yet), not 500
- [ ] SI's full test suite passes unchanged
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] Core changed only by the three permitted one-line includes (`base.py`, `config/urls.py`, `Makefile`)

## Update docs (required)
- docs/DEPLOY.md (merge driver note)
- docs/STRUCTURE.md (confirm folder map)
- TODO.md: move "0.1" to Done (and "0.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 0.1 Create the BR repo from Smart Inventory` with footer `Refs: 0.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
