# 16.3: Station pages and corrections by the Admin

**Recommended model: sonnet**, because forms on finished data. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). BR will correct names, speeds, platforms and store areas after the start.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `backend/apps/br_map/services_edit.py`
- `frontend/src/features/br-map/EditDrawer.tsx`
- `docs/WORKFLOW.md` (Rail map)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=16.3`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Station page: photo, names, code, kind, platforms, height, division, neighbours, responsible store. Photos uploaded by the Admin with source and permission text.
2. Admin edits station facts, section facts (speed, single or double, state), store area by choosing sections on the map, and level crossings and bridges. Each change has a reason and history. "To be confirmed" areas are listed until confirmed.
3. Excel out and in for stations and sections, with a check page that shows what will change.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] A corrected speed shows on the map at once and survives a new import
- [ ] Changing a store's area changes the responsible people in the panel
- [ ] Playwright: edit a station, confirm an area
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_map.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(16.3): <summary>` (or `fix`, `chore`) and `git push origin phase/16-rail-map`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").

This was the last step of the phase. Next: `docs/prompts/phase-16-99-audit.md`.
