# 14.2: Challan, gate pass and genuineness check

**Recommended model: sonnet**, because the layout is given, the parts exist. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). A challan PDF exists. It must follow the real Tongi challan and the mockup.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Challan)
- `backend/apps/br_reports/challan.py`
- `backend/apps/br_reports/numwords.py`
- `docs/mockup/theme.html` (challan on the stock out page)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=14.2`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Layout as in the mockup: government line, office, place, memo number, date, receiver, table (serial, item, condition, quantity in figures and Bangla words, remarks joined over the rows), three signature spaces. A4, several pages with repeated head when needed.
2. Stock out, requisition, transfer: same template, own remarks. Transfer remarks name the ordering officers. Gate pass with the same number.
3. QR code to a public page that shows only: genuine or not, number, date, store, number of lines, state. No names, no quantities. The address holds a random key, not the id.
4. Reprint shows "copy" and the time. A cancelled paper prints with "বাতিল".

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] Bangla letters joined correctly in the PDF (compare an image of the page with a stored one)
- [ ] 1, 12 and 40 lines print without a cut row
- [ ] The public page leaks no name and no quantity, and a guessed key gives "not found"
- [ ] Quantity words from 0 to 99,999 tested, including feet and inches
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_reports.md`, `docs/API.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(14.2): <summary>` (or `fix`, `chore`) and `git push origin phase/14-papers`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
