# 11.2: Remove the Smart Inventory name, link and unused parts

**Recommended model: sonnet**, because wide but simple changes, protected by the gates. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The code still carries the name of the old base product in compose, package names, titles, e-mails and settings. BR must see only its own system.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/STRUCTURE.md`
- `docker-compose.yml`
- `docker-compose.prod.yml`
- `.env.example`
- `frontend/package.json`
- `frontend/src/editions/`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=11.2`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Remove the git remote note, the word "Smart Inventory", `smart-inventory`, `smart_inventory` and `si-` from compose files, image names, `.env.example`, `frontend/package.json`, page titles, e-mails, seed data, Keycloak theme texts and docs. Database default becomes `br_pway`, compose project `br-pway-mms`. Keep the Django app labels (`inventory`, `masterdata`, `warehouses`, `workflow`...) and every migration file as they are.
2. Remove the edition switch in `frontend/src/editions/`: BR is the only edition. Remove `merge=ours` lines from `.gitattributes`.
3. List the old screens and API routes that no BR screen or test uses (`custody`, `labels`, `scan`, `entitlements`, `analytics` widgets, `imports`...). Remove their menu entries and routes from the web app now. Remove backend code only if nothing in `br_*` or its tests needs it; otherwise leave it and note it in `docs/STRUCTURE.md`.
4. Move the old BR settings and permission entries that lived in the "extension hooks" next to the code that uses them only where this makes a file simpler. No big moves.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] `git grep -iE "smart.?inventory"` finds nothing outside `docs/archive/` and migration files
- [ ] A fresh `make up` on an empty volume starts, migrates and seeds
- [ ] No menu entry opens a page that is not in `docs/WORKFLOW.md`
- [ ] All backend tests that still apply pass; each removed test is listed with its reason
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/STRUCTURE.md`, `docs/DEPLOY.md`, `docs/API.md`, `.env.example`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(11.2): <summary>` (or `fix`, `chore`) and `git push origin phase/11-own-project`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
