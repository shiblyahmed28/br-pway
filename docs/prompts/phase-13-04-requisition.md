# 13.4: Requisition from request to stock out

**Recommended model: opus**, because the most used flow, on web and phone. Claude Code: `/model opus`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). Requisitions work, but limits and the approval switch are ignored (BUG-201, BUG-202) and the collection code goes to the wrong person.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/WORKFLOW.md` (Requisition and limits)
- `backend/apps/br_store/services_req.py`
- `backend/apps/br_store/views_req.py`
- `backend/apps/br_store/views_mobile.py`
- `docs/mockup/theme.html` (চাহিদাপত্র, mobile screens)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=13.4`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: BUG-202.

## Task
1. Entered by mate, keyman, wayman, or by keeper or SSAE for them. If the SSAE enters it, AEN/SAEN approves instead.
2. SSAE: approve, approve less, send back, reject. A line above the limit goes to AEN/SAEN; the SSAE can cut it to the limit and let it go at once. Other lines never wait for it.
3. SSAE approval can be switched off per store: then lines within the limit go straight to the store and lines above still go to AEN/SAEN (closes BUG-202).
4. Keeper marks "ready", the requester gets a message. The stock out is confirmed by the SSAE's OTP exactly as in 13.3, with the same function, and the challan is printed.
5. One status line for the requester: sent, SSAE decided, AEN/SAEN decides, ready, issued, with date, person and reason. Whether the requester sees exact stock is a setting (default: in stock, low, none).

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.

## Acceptance criteria
- [ ] BUG-202 closed: tests with the switch on and off
- [ ] A requisition with one line above and one within the limit: the second can be issued while the first waits
- [ ] The requester never sees another person's requisitions, and exact stock only when the setting allows it
- [ ] Playwright: mate sends, SSAE approves, keeper prepares, OTP, challan
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/br_store.md`, `docs/API.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(13.4): <summary>` (or `fix`, `chore`) and `git push origin phase/13-workflow`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
