# 19.5: Real offices, people and items

**Recommended model: sonnet**, because imports with checks, no new rules. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The pilot starts with fresh opening stock. All 49 stores are prepared, West goes live first.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Rollout, Open points for BR)
- `backend/apps/br_items/cleanup/`
- `backend/apps/br_org/management/commands/`
- `docs/data/`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=19.5`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Excel templates with a check page before saving: offices, people with post and number, gangs with km, items, reorder levels, limits, memo numbers, opening stock. Errors name sheet, row and reason in Bangla.
2. `make real-setup` on an empty production database: offices, posts, settings, categories, conditions, cleaned items. No demo record.
3. Go-live page: 49 stores with what is missing, West first. Export of the open questions for BR.
4. List under Blocked in `TODO.md` what only BR can give, each with the value used until then.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] Import of the 526 item rows gives the cleaned list, with a report of joined rows
- [ ] A template with ten planted errors reports all ten and saves nothing
- [ ] `make real-setup` on an empty database ends with 49 stores "preparing" and no stock
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/MANUALS.md`, `docs/DEPLOY.md`, the templates in `docs/data/`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(19.5): <summary>` (or `fix`, `chore`) and `git push origin phase/19-go-live`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").

This was the last step of the phase. Next: `docs/prompts/phase-19-99-audit.md`.
