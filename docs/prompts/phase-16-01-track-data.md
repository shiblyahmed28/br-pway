# 16.1: Real track, stations and sections

**Recommended model: opus**, because the quality of the map depends on this data. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). `br_map` has lines and segments from OpenStreetMap, but no clean section between two stations. The map must work like the IndiaRailInfo screens BR showed: click a track and get that section.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Rail map)
- `backend/apps/br_map/models.py`
- `backend/apps/br_map/management/commands/`
- `backend/apps/br_map/sources.py`
- `docs/data/stations-demo.json`
- `docs/data/lines-define.json`
- `deploy/br/maps/`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=16.1`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Import from a Bangladesh OpenStreetMap extract file given by path (`make map-data FILE=...`); never download inside the app. Store the file date and the credit "© OpenStreetMap contributors".
2. Build a graph of the track, snap stations to it, and cut it into sections from station to station with the real curve, length, gauge, single or double, state (open, closed, being built). Siding and yard tracks are kept apart and drawn only at high zoom.
3. Stations: Bangla and English name, code, kind, position. Match with the station list; write an unmatched report as Excel for BR to correct. Hand corrections are never overwritten by a later import.
4. Responsibility: section or km range to store, using gang and section km where they exist, otherwise the nearest store along the track, marked "to be confirmed".
5. Simplify shapes per zoom level. Serve as one cached file with an ETag, under 1.5 MB.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] Every pair of neighbouring stations on an open main line has exactly one section or two for double track (check command, exceptions listed)
- [ ] Total length by gauge is written in the report next to a public figure from Bangladesh Railway, with the source
- [ ] Importing twice changes nothing; a hand correction survives
- [ ] All 49 stores have a position on or beside the track
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_map.md`, `docs/DATABASE.md`, `docs/API.md`, `docs/DEPLOY.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(16.1): <summary>` (or `fix`, `chore`) and `git push origin phase/16-rail-map`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
