# 19.1: Demo data for the new flows

**Recommended model: sonnet**, because data only, through the real services. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The demo seed tells the old story. The show for BR needs the new one, for all roles up to the DG.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `backend/apps/br_dash/demo_story.py`
- `backend/apps/br_org/seeding.py`
- `docs/WORKFLOW.md`
- `docs/KPI.md`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=19.1`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Thirteen months for all 49 stores through the real services: requisitions, direct issues, receipts, transfers with several items, returns, damage, counts, purchase requisitions of different age, returns on time, late and missing, so that every KPI and trend shows something to talk about.
2. Rajbari is the story store, as in the mockup: gang 12, Abdul Majid, an over-limit issue, a sent back receipt, a transfer from Kushtia.
3. Demo mode only, refused on a production installation. Names are invented. Reset in under 10 minutes; progress is shown.
4. `docs/MANUALS.md`: demo script of 20 minutes from the mate's phone to the DG's page.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] Every web and app screen shows useful data after the seed
- [ ] The seed is refused without `BR_DEMO_MODE=true`
- [ ] Playwright walks the whole demo script
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(19.1): <summary>` (or `fix`, `chore`) and `git push origin phase/19-go-live`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
