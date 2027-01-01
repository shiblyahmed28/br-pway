# 15.2: Public home page and login

**Recommended model: sonnet**, because layout is given. Claude Code: `/model sonnet`.

## Context
BR P-Way MMS is the material system of Bangladesh Railway for its 49 permanent way stores (SSAE/WAY). The first page anyone sees. It must look like the railway, not like a template.

## Read first
- `AGENTS.md`: follow it strictly
- `TODO.md`: the rows for this step
- `docs/mockup/theme.html` (পাবলিক হোম ও লগইন)
- `docs/WORKFLOW.md` (Public home page, Login rules)
- `frontend/src/routes/router.tsx`
- `docs/modules/web-shell.md` (shell and shared parts, made in 15.1)

The decisions are already made in `docs/WORKFLOW.md`. Do not ask for them again and do not change them.

## Carried over (do first)
Run `make due PHASE=15.2`. Close every listed row; its "done when" is an acceptance criterion of this step. Known when this was planned: none.

## Task
1. Build the page as in the mockup: strip, header, locomotive photo with the blue and yellow angle, login box in the picture, notices, forms and guides, freight train band with the five steps, office search, contact, credits.
2. Login in the box, in steps: number and password, then the OTP, then the home page of the role. Links "First login" and "Forgot password" lead to number, OTP, new password. Show or hide password, countdown, new code, change number, clear Bangla errors. If the master setting is `new_browser`, show "Remember this computer" and the OTP step only when the server asks for it. **The mockup shows only number and OTP: `docs/WORKFLOW.md` wins here.** Build the password steps in the same style and the same box, without making the picture smaller.
3. Notices, forms and contact lines are records the Admin edits (title, date, file, order, visible). Until they are filled, the section shows a plain empty text, never sample notices.
4. Public API gives offices (name, AEN/SAEN, DEN, zone), notices and files only. Cache it. No stock, people or numbers.
5. Photos as AVIF or WebP in three widths, first view under 400 KB, credit line in the footer.

## Do not
- Do not edit or delete a migration, and do not reset a database to get past an error.
- Do not write rules in views or components. They belong in the services named above.
- Do not add colours, fonts or UI libraries. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`.
- Do not copy sample people, quantities or kilometres from the mockup into code.

## Acceptance criteria
- [ ] The page never mentions phases and never shows people, stock or phone numbers of people (test on the public API)
- [ ] Works at 360, 768, 1366 and 1920 px without sideways scrolling
- [ ] Lighthouse on the built page: accessibility at least 95, performance at least 85
- [ ] Playwright: wrong number, wrong password, wrong code, right login, first login, forgotten password, return to the asked page
- [ ] Tests exist for every new service function and endpoint, including office scope and refused roles
- [ ] Every new user action has a Playwright test in `frontend/e2e/`, or this step changes nothing a user sees
- [ ] Labels exist in Bangla and English

## Completion protocol (required, in this order; see AGENTS.md)
1. `make ci`. Fix and run again until it passes.
2. `make e2e`. Fix and run again until it passes.
3. Manual test in Chrome: run and, where missing, first write the cases in `docs/MANUALS.md` for this step.
4. Check every acceptance criterion against the code, with evidence. Something you cannot finish gets a `CO` row (or `BUG` row) with a target step. It is never only mentioned in the report.
5. Update `docs/modules/public_site.md` (new), `docs/API.md`, `docs/MANUALS.md`, `TODO.md` and `CHANGELOG.md`. Then `make status-check` and `make status`.
6. Commit `feat(15.2): <summary>` (or `fix`, `chore`) and `git push origin phase/15-web-ui`.

## Finish with
A report: files changed, results of `make ci` and `make e2e`, the table criterion | met | evidence, rows added or closed in `TODO.md`, and small choices you made (also listed under "Decisions to review").
