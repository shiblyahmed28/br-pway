# Phase 12 audit: Login, store names, acting persons

Date: 2026-12-28 · Agent/model: Claude Code, Opus 5.6 · Branch: phase/12-login-people
**Result: PASS**

## 1. Acceptance audit
Checked against the code at `7476941`. Test files without a folder are in `backend/apps/br_login/tests/`.

| Sub-phase | Criterion | Met | Evidence (file / test / output) |
|---|---|---|---|
| 12.1 | Wrong, expired, reused, locked, unknown number, inactive person | ✅ | `test_wrong_and_expired_codes`, `test_a_ticket_opens_nothing_and_works_once`, `test_five_wrong_tries_lock_for_15_minutes_and_a_new_code_does_not_reset_the_count`, `test_the_answers_are_the_same_for_every_number`, `test_a_person_who_is_switched_off_gets_no_code_by_any_way` |
| 12.1 | First login, later login, wrong password without an SMS, forgotten password, other sessions ended | ✅ | `test_the_first_login_sets_a_password_and_signs_in`, `test_number_and_password_then_the_code_opens_the_session`, `test_a_wrong_password_sends_no_sms`, `test_a_forgotten_password_ends_every_other_login_and_tells_the_person` |
| 12.1 | A password without the code opens nothing, a ticket works once | ✅ | `test_a_ticket_opens_nothing_and_works_once` |
| 12.1 | `every_login` and `new_browser` both work, the Admin always needs the code | ✅ | `test_the_setting_decides_when_the_website_asks_for_the_code`, `test_an_admin_needs_twelve_characters_and_always_the_code` |
| 12.1 | Refresh rotation, stolen token, session timeout, CSRF | ✅ | `test_the_phone_gets_new_tokens_and_the_old_ones_stop`, `test_an_old_refresh_token_ends_the_login_of_the_phone`, `test_the_session_ends_after_30_minutes_without_use`, `test_a_change_needs_the_csrf_token_and_our_own_page` |
| 12.1 | Production refuses `OTP_FIXED_CODE` | ✅ | `test_production_refuses_to_start_with_a_fixed_code` |
| 12.1 | No password, code or token in the logs | ✅ | `test_no_password_code_or_token_is_logged` |
| 12.2 | No Keycloak in the stack, `make up` ready faster | ✅ | `docker compose config --services` lists 7 services, none of them Keycloak. 28 s instead of 67 s, measured in 12.2, not again here |
| 12.2 | `git grep -i keycloak` finds nothing outside the archive and migrations | ⚠️ in part | No code that runs. Left on purpose: plan, changelog, decisions, the prompts, the update guide, and two restore scripts, so that a backup of before 12.2 can still be restored. Listed under "Decisions to review" since 12.2 |
| 12.2 | Every demo role signs in with number, password and code | ✅ | LOGIN-6 in `e2e/br-manual.spec.ts`; eight people by hand |
| 12.2 | First login and forgotten password on the website | ✅ | "a new user chooses a password at the first login, forgets it and chooses another" in `e2e/br-admin.spec.ts` |
| 12.2 | Old users do the first login once, no old password is copied | ✅ | `docs/DEPLOY.md`; a token of the old server is refused: `test_a_token_of_the_old_login_server_opens_nothing` |
| 12.2 | `make e2e` passes with the new sign-in helper | ✅ | Section 4 |
| 12.3 | Every screen, paper and message shows the full store name | ✅ | `test_no_answer_holds_the_name_of_a_store_alone` reads the answers of the API; `test_no_other_code_builds_the_name` and `storeName.test.ts` for the code; challan and SMS seen by hand |
| 12.3 | An approval sent during leave is answered by the acting person and refused for the absent one | ✅ | `test_an_approval_sent_during_leave_is_answered_by_the_acting_person_only`; by hand with challan CH/SSAEWAY-CML/2026/0076 |
| 12.3 | A store that is not live refuses every movement | ✅ | The check is inside the one posting function. `test_only_a_live_store_moves_stock` goes through every kind, `test_a_real_posting_of_a_store_that_is_not_live_is_refused_and_changes_nothing` really posts. One exception, decided in D-BR-126: a store in preparation takes its opening stock |
| 12.3 | 49 stores: 26 West, 23 East | ✅ | `test_26_stores_in_the_west_and_23_in_the_east`; the demo on this machine counts the same |
| all | Tests for new services and endpoints, office scope and refused roles | ✅ | `br_login/tests`, `br_org/tests/test_acting.py`, `br_items/tests/test_acting_and_live.py`, `backend/tests/authz/` |
| all | Each new user action has a browser test | ✅ | LOGIN-6 and 7, COMMS-7 and 8, ORG-23 to 25, the first login in `br-admin.spec.ts` |
| all | Labels in Bangla and English | ✅ | `pnpm i18n:check`, part of `make ci` |

## 2. Gaps and bugs found
| ID | Type | Description | Fix | Test added |
|---|---|---|---|---|
| BUG-214 | bug | An absent In-Charge still counted as In-Charge for papers they wrote, so the In-Charge step was skipped | `cc6f579` | `test_a_paper_the_absent_in_charge_writes_still_waits_for_the_acting_person` |
| none | test gap | Ways into the login that must stay shut had no test (old tokens, a code of another number, a switched-off person, a spoofed address) | `cc6f579`; the code was already right | `test_who_gets_in.py` |
| none | test gap | The test for stores that are not live named two kinds of movement that do not exist and never posted anything | `f73374d`; the code was already right | see 12.3 above |
| CO-246 | gap | The stock figure an approver sees on a requisition includes unserviceable pieces | target 13.4 | with the step |
| CO-247 | gap | Doubled or wrong office words for a Chief Engineer | target 15.8 | with the step |

## 3. Blockers (need Shibly's decision)
None.

## 4. Quality gates (final run, after all fixes)
Run on `7476941` in a clean clone with `.env` made from `.env.example`.

| Gate | Result | Notes |
|---|---|---|
| make ci | ✅ | 4,726 backend tests passed, 33 skipped; 406 screen tests passed; lint, types, migrations and build clean |
| make e2e | ✅ | 47 of 47 passed, 5.3 min |
| Manual test in Chrome | ✅ | What was walked, and what was not, is in the run log of `docs/TEST-CASES.md`. Transfer, purchase requisition and monthly return were not walked by hand in this phase; the browser tests run them |
| Carry-overs and bugs due in this phase | closed: 7, open: 0 | CO-212, 213, 227, 235, 242, 243, BUG-214 |

## 5. Docs checked / updated
- Updated in the phase: README, CHANGELOG, TODO, STATUS, API, DATABASE, DECISIONS, DEPENDENCIES, DEPLOY, GAPS, MANUALS, REQUIREMENTS, STRUCTURE, TEST-CASES, `modules/login.md`, `modules/br_org.md`, `modules/br_comms.md`.
- Searched for names of the old login and for files that do not exist: AGENTS, WORKFLOW, KNOWN-LIMITS, KPI, the other module documents and the prompts of phases 13 to 19. The only files named and not there are ones a later step makes (`rulebook.py`, `kpi.py`). Every new address of the API is in `docs/API.md`.

## 6. Git
Merged into master with tag `phase-12-done`. The merge commit is the one the tag points to.

## 7. Tests removed or replaced in this phase
| Tests | Reason |
|---|---|
| `test_authentication.py`, `test_keycloak_admin.py`, `test_keycloak_admin_users.py`, `test_login_events.py`, `jwt_helpers.py` (44 tests) | They tested the old login server and its event reader. The new login has its own tests in `br_login/tests` |
| `test_prod_settings.py` (2 tests) | It checked only that production refuses the mock of the old login server. `test_production_refuses_to_start_with_a_fixed_code` starts the production settings now |
| `OtpStep.test.tsx`, `SetPasswordRoute.test.tsx` (14 tests) | The pages are gone; `br-login/login.test.tsx` tests the new ones |

## 8. Left as it is
- The walk changed the demo data on this machine: two challans of Cumilla, one rejected stock out, two ended acting assignments. `make seed-br-reset` starts it over.
- The stock-out code still goes to the person who issues (CO-228, 13.3), and a store can go live without a memo number (CO-245, 14.1).
- Codes go by e-mail as long as no SMS provider is set up (D-BR-124); no real SMS was ever sent (CO-224).
