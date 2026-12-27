# 18.5: Screens for Store Keeper and SSAE

**Recommended model: sonnet**, because layout is given. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The keeper mostly uses the web, the SSAE needs the OTP and decisions on the phone.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/theme.html` (মোবাইল অ্যাপ, স্টোর কিপার ও SSAE)
- `docs/WORKFLOW.md` (Direct stock out, Stock in)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=18.5`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. SSAE home with decisions first, then low items. OTP page: the code large, below it what will leave the store, and the button "not my instruction". It opens from the push message.
2. Requisition decisions, own stock out, stock in with camera, transfer receipt, stock list, count.
3. Camera: page edges found, turned, made smaller, "readable" check, several pages.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] From push message to visible code in two taps
- [ ] "Not my instruction" cancels the paper and the keeper sees it
- [ ] Image tests; integration test for stock in with two photos and for stock out with OTP on two devices
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new app screen has an image test, and every new flow an integration test, in `mobile/`
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome and in the app on an emulator or phone: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(18.5): <summary>` (or `fix`, `chore`) and `git push origin phase/18-flutter-app`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
