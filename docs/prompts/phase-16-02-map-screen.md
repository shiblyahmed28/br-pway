# 16.2: Interactive map screen

**Recommended model: opus**, because the screen BR will judge first. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Data from 16.1. The old MapLibre page is replaced. The mockup shows the behaviour; its straight lines are only a sample.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/theme.html` (রেল ম্যাপ)
- `docs/WORKFLOW.md` (Rail map)
- `frontend/src/features/br-map/`
- `frontend/src/api/brMap.ts`
- `docs/modules/web-shell.md` (shell and shared parts, made in 15.1)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=16.2`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. MapLibre stays as engine, with our own quiet style: white land, blue-grey water, no foreign place names. Real curves, gauge colours, double lines as two rails, closed lines dashed.
2. Names: junctions first, the rest by zoom, never overlapping. Search by Bangla name, English name or code flies to the place.
3. Click a track: yellow outline around the section and the side panel with from, to, gauge, single or double, speed if known, length, number of stations, responsible store, AEN/SAEN, DEN, gang, with a call button on phones. Click a station: its page with the neighbours. Click a store: value, low items, return state and people, if the person may see that store.
4. Empty facts are left out, never guessed. Buttons: whole country, my area, zoom. The state is in the address, so a link opens the same view.
5. Works by touch, with the keyboard (list of stations and sections beside the map) and without the background file.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Clicking at 20 places on five lines selects the right section (Playwright with stored coordinates)
- [ ] 60 frames per second when moving on a normal laptop, first view under 3 seconds (measured)
- [ ] Another DEN's store shows no stock (test)
- [ ] Screenshots: whole country, junction, double line, station, store
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_map.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(16.2): <summary>` (or `fix`, `chore`) and `git push origin phase/16-rail-map`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
