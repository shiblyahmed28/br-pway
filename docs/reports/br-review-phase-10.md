# BR review, phase 10 (Demo hardening)

Phase-reviewer on `9525997..19a3541`. Verdict: **PASS WITH FIXES**, no blockers. All ten points were fixed.

| Id | Finding | Fix |
|---|---|---|
| S1 | `restore-test.sh` and a real restore could start Smart Inventory's image on a shared server | Third compose file in the default; `DEPLOY.md` B8 has "Restore for real" with `COMPOSE` |
| S2 | The message "items reached the store" promised a second message that a finished requisition never gets | The wording says to contact the store |
| S3 | An old draft purchase requisition was sent without the category check | `submit` checks again; test |
| N1 | A draft save already on its way could still arrive after the delete | The delete waits for it; test |
| N2 | Two lines of one item each counted the whole stock | They share it; test |
| N3 | A deadlock in opening stock or a return stopped the demo seed half way | Both are tried again, like the issues |
| N4 | `DEPLOY.md` did not say that a second database role is needed against TRUNCATE | Said there and in `TOR-COMPLIANCE.md` |
| N5 | Port 8088 written out in the Nginx block | `<APP_PORT>` |
| N6 | Two clean-up groups with the identical name got no hint | They do; test |
| N7 | `br_setup --structure` made no administrator role | Seed step `admin_role`; test |
