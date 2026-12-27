# 19.2: Whole workflow and every setting

**Recommended model: opus**, because last chance to find what single steps missed. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). All parts exist. This step proves `docs/WORKFLOW.md` line by line.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md`
- `docs/GAPS.md`
- `docs/KPI.md`
- `TODO.md`
- `docs/audits/`

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=19.2`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Make `docs/TRACE.md`: every rule of the workflow, with screen, code and test. A rule without a test gets one.
2. Test every master setting both ways, in general and per store, through the screens where people notice it.
3. Roles times endpoints: a table of all API routes and all roles with the expected answer, checked by a test. New routes without a row fail.
4. Load: 300 people at once, 49 stores submitting on the same day, 10,000 papers. Write the slowest pages and fix those over 2 seconds.
5. Security: OWASP ASVS level 1 list for login, upload, public pages, PDF and QR; dependency scan; headers.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] No line in `docs/TRACE.md` without a passing test
- [ ] Every row in `docs/GAPS.md` is closed with its test name
- [ ] The role table covers 100% of the routes
- [ ] Load and security results are in the audit report, nothing serious open
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/TRACE.md` (new), every outdated file in `docs/`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(19.2): <summary>` (or `fix`, `chore`) and `git push origin phase/19-go-live`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
