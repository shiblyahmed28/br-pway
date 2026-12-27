# 13.6: Store-to-store transfer with several items

**Recommended model: opus**, because two stores, stock on the way, four levels of officers. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). An order holds one item today (CO-201).

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Store-to-store transfer)
- `backend/apps/br_transfer/services.py`
- `backend/apps/br_transfer/models.py`
- `backend/apps/inventory/services/transfers.py`
- `docs/mockup/theme.html` (স্থানান্তর)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=13.6`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: CO-201.

## Task
1. Header and lines for request, order, challan and receipt. Existing one-item orders become an order with one line (data migration).
2. Who orders: same AEN/SAEN: that officer; different AEN/SAEN: the DEN; different DEN: the CE; East to West or back: the CE of the sending zone. One function decides, tests cover all four.
3. Dispatch is confirmed by the sending SSAE's OTP, prints one challan and one gate pass for all lines and names the ordering officers in the remarks. Stock is "on the way" and usable in neither store.
4. Receipt per line: all correct posts at once without approval; short or damaged lines wait for AEN/SAEN of the receiving store, the rest is usable at once.
5. Inspection on arrival: off by default, per store. Sending to a store that is not live closes when the signed paper challan is uploaded.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] CO-201 closed: an order with three items gives one challan with three lines
- [ ] Who-orders test for the four cases, using the real 49 stores
- [ ] Stock of both stores plus "on the way" always equals the starting total (property test)
- [ ] Playwright: ask, order, dispatch with OTP, receive with one short line, AEN approves
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_transfer.md`, `docs/DATABASE.md`, `docs/API.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(13.6): <summary>` (or `fix`, `chore`) and `git push origin phase/13-workflow`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
