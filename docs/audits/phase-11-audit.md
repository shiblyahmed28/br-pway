# Phase 11 audit: Own project, clean rules and gates

Date: 2026-12-28 · Agent/model: Claude Code, Opus 5.6 · Branch: phase/11-own-project
**Result: PASS**

## 1. Acceptance audit
Checked against the code at `7545d79`.

| Sub-phase | Criterion | Met | Evidence (file / test / output) |
|---|---|---|---|
| 11.1 | Both gates pass from a clean clone with only `.env` from `.env.example` | ✅ | Section 4. The clone ran with other port numbers, because the demo on this machine holds the usual ones |
| 11.1 | `make e2e` leaves the normal database unchanged | ✅ | Row counts of 159 tables before and after in the 11.1 run (`docs/TEST-CASES.md`, run log); equal except two messages of the demo's own scheduler. `scripts/e2e.sh` has not changed since. Not counted again in this audit |
| 11.1 | The e2e seed takes under 60 seconds | ✅ | 29 s in the final run |
| 11.1 | Every old open note is in a CO row, `KNOWN-LIMITS.md` or the dropped list | ✅ | `docs/archive/v1/OPEN-NOTES.md` |
| 11.1 | "upstream" only in the archive | ✅ | The search finds one more file: the prompt of 11.1 itself, which gives the order to remove it |
| 11.2 | The old product name is only in the archive and migrations | ✅ | `git grep -liE` outside the archive: nothing |
| 11.2 | A fresh `make up` on an empty volume starts, migrates and seeds | ✅ | Done in 11.2 (run log). Not repeated here; both gates migrate from zero, and the e2e stack also seeds |
| 11.2 | No menu entry opens a page that is not in `docs/WORKFLOW.md` | ✅ | `frontend/src/routes/pageRoutes.tsx`; menus of all roles seen in Chrome |
| 11.2 | Tests that apply pass, each removed test has a reason | ✅ | Sections 4 and 7 |
| 11.3 | The API list equals the table in `docs/WORKFLOW.md` | ✅ | `test_the_api_lists_the_table_of_the_workflow_document` |
| 11.3 | Keeper, SSAE, AEN, DEN, CE, ADG and DG get 403 on change | ✅ | `test_nobody_but_the_admin_changes_a_setting`; for an install that already ran: `test_an_install_that_ran_takes_the_settings_right_away_from_the_den` |
| 11.3 | A paper sent before a change finishes under the old rule | ✅ | `test_a_paper_sent_before_a_change_finishes_under_the_old_rule` |
| 11.3 | Every setting has a two-way test or a CO row with a target | ✅ | `test_every_setting_is_turned_both_ways_by_a_test_or_waits_for_a_step`; waiting rows CO-226 to CO-239 |
| all | Tests for new services and endpoints, with office scope and refused roles | ✅ | `test_master_settings.py`, `test_settings_both_ways.py`, `test_testing_db.py`, `test_small_story.py` |
| all | Each new user action has a browser test | ✅ | TC-SET-1 to 4 in `e2e/br-rows-admin.spec.ts`; TC-STORE-31 in `e2e/br-rows-store.spec.ts`. Correcting a receipt (TC-STORE-32) has a page test and was done by hand |
| all | Labels in Bangla and English | ✅ | `pnpm i18n:check`, part of `make ci` |
| audit | No file outside the archive sends a reader to an old rule, prompt or repo | ✅ | Search for archive links and for file names that do not exist; two dead names corrected |

## 2. Gaps and bugs found
| ID | Type | Description | Fix | Test added |
|---|---|---|---|---|
| BUG-209 | bug | On an install that already ran, a DEN still had "Store settings" in the menu | `4bb554c` | `test_an_install_that_ran_takes_the_settings_right_away_from_the_den` |
| BUG-210 | bug | A stock out or receipt that was sent back could not be corrected, nobody was told, its stock stayed held | `c49517e`, `e3af558` | `test_a_paper_sent_back_is_corrected_and_sent_again`, page tests, TC-STORE-31 |
| BUG-211 | bug | English words on the Bangla dashboard; a gap in two messages | `c49517e` | `auditWords.test.ts` |
| BUG-212 | bug | A record of another office left an empty page | `e3af558` | `recordRefused.test.tsx` |
| BUG-213 | bug | Steps of the same moment were listed in the wrong order | `58ae49d` | `test_steps_of_the_same_moment_keep_their_order` |
| CO-225 | gap | "Page not found" had not been seen in Chrome | closed | seen |
| CO-240 | gap | Not every answer reaches the sender (damage report, category move, count) | target 13.1 | with the step |
| CO-241 | gap | English name of the sender on the Bangla approval page | target 15.8 | with the step |
| none | docs | Two wrong file names in `TEST-CASES.md`, a removed file in `DATABASE.md` | with this report | none |

## 3. Blockers (need Shibly's decision)
None.

## 4. Quality gates (final run, after all fixes)
Run on `7545d79` in a clean clone with `.env` made from `.env.example`.

| Gate | Result | Notes |
|---|---|---|
| make ci | ✅ | 4,729 backend tests passed, 29 skipped; 394 screen tests passed; lint, types, migrations and build clean |
| make e2e | ✅ | 44 of 44 passed, 8.0 min |
| Manual test in Chrome | ✅ | Every role; what was walked is in the run log of `docs/TEST-CASES.md`. Dispatch of a transfer was only run by the browser tests |
| Carry-overs and bugs due in this phase | closed: 6, open: 0 | BUG-209 to 213, CO-225 |

Two earlier runs did not count. On `c49517e` the browser tests were stopped from outside after 6 of 44; the logs do not say by what, and it did not happen again. On `58ae49d` `make ci` failed on the layout of one line, corrected in `7545d79`.

## 5. Docs checked / updated
- Updated: TODO, STATUS, CHANGELOG, DATABASE, TEST-CASES, `modules/br_store.md`.
- Searched for names of removed parts and for files that do not exist, nothing else found: README, AGENTS, API, STRUCTURE, DEPLOY, MANUALS, REQUIREMENTS, WORKFLOW, DECISIONS, KNOWN-LIMITS, GAPS, KPI, the module documents and the prompts of phases 12 to 19.

## 6. Git
Merged into master with tag `phase-11-done`. The merge commit is the one the tag points to.

## 7. Tests removed or replaced in this phase
| Tests | Reason |
|---|---|
| 30 browser test files of the old base (`*-phase*.spec.ts`, `demo-v1`, `smoke`, `seeded-users` and others) | The pages belonged to the old product. Kept to read in `docs/archive/v1/e2e/` |
| `analytics`, `identification`, custody (backend) | The parts were removed in 11.2 (D-BR-117) |
| Tests of old base screens (scan, labels, dashboards, stock documents, old settings and layouts) | The screens were removed in 11.2 |

## 8. Left as it is
- The walk changed the demo data on this machine (papers of Cumilla, the November return is now locked). `make seed-br-reset` starts it over.
- Two values differ from `docs/WORKFLOW.md` until their step: codes go by e-mail (CO-227, 12.1) and the stock-out code goes to the issuer (CO-228, 13.3).
