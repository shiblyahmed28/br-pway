# BR audit, phase 9 (Phone app)

Three prompts audited by the subphase-auditor on `b9981a1`, one per sub-phase. All three returned BUGS. Status is updated as each is fixed.

| Id | Finding | Status |
|---|---|---|
| 9.1-B1 | The account message sends a person without e-mail to Keycloak's "Forgot password", which cannot reach them; the working page `/br/set-password` was not linked | FIXED (`test_gate_api.py`, the message links `/br/set-password`) |
| 9.1-B2 | Who has a mobile number and an e-mail gets the e-mail prefix as user name (D-BR-018), but the phone app says to sign in with the mobile number | FIXED (hint and label say "mobile number or user name"; the user name is shown after the password is set) |
| 9.1-B3 | When `/br/me/scope/` fails a requester gets the officer home, with no retry | FIXED (`mobile.test.tsx` "without an answer on who this is") |
| 9.1-B4 | The language chosen in the app does not reach the Keycloak page | DEVIATION-RECORDED (UPSTREAM-011; the sign-in page has its own language menu) |
| 9.1-gap | Sign-in controls 44 px (48 asked); no tests for the start page, the desktop link and the officer home; no 360x740 screenshots | FIXED (48 px on phones, tests); 360x740 screens taken; the install prompt on a real phone is under [human/browser] in TODO.md |
| 9.2-B1 | A request that was sent back is on no list of the phone and cannot be changed or sent again | FIXED (`test_a_request_that_was_sent_back_is_on_the_phone_and_can_be_sent_again`) |
| 9.2-B2 | A lost answer while sending cancels a request that was sent, or a second try makes a double | FIXED (`test_send_is_one_step_and_a_repeated_press_makes_no_double`, `test_a_send_that_is_refused_leaves_no_draft`) |
| 9.2-B3 | A return request can be sent twice | FIXED (`test_a_return_is_asked_once_however_often_the_button_is_pressed`) |
| 9.2-B4 | With `via=APP` a requester can write in another person's name, also of another store | FIXED (`test_a_requester_writes_only_for_themselves_and_their_own_store`) |
| 9.2-B5 | Goods issued but not collected can be asked back | FIXED (`test_only_what_was_collected_can_be_asked_back`) |
| 9.2-B6 | Tracking says "collected" while items are still to come; times of a reversed or first issue | FIXED (`mobile.test.tsx` "a part that was collected is not the end") |
| 9.2-B7 | `short` lets a requester work out the exact stock | FIXED (`test_a_requester_is_not_told_that_the_store_has_too_little`) |
| 9.2-B8 | "Cancel" is shown to people who may not cancel | FIXED (`mobile.test.tsx` "who only follows a request cannot withdraw it") |
| 9.2-B9 | A return on the desktop ignores what already waits from the phone | FIXED (`test_the_desktop_does_not_book_what_already_waits_from_the_phone`) |
| 9.2-B10 | The home page counts returnable lines nobody sees | FIXED (the count is removed) |
| 9.2-B11 | An item switched off for the store can still be asked through the API | FIXED (`test_an_item_that_is_switched_off_for_the_store_cannot_be_asked`) |
| 9.2-gap | Alerts open the list and not the request; no optimistic updates; tests | FIXED (link to the request, messages marked read at once, tests); other optimistic updates: DEVIATION-RECORDED (D-BR-098) |
| 9.3-B1 | AEN, SAEN and DEN cannot answer a forwarded requisition on the phone (403) | FIXED (`test_an_officer_opens_the_requisition_that_was_forwarded_to_them`) |
| 9.3-B2 | Quick stock out keeps stock held when the code cannot be sent; a retry makes a second document | FIXED (`mobile.test.tsx` "a code that could not be sent does not hold the stock twice") |
| 9.3-B3 | A quantity below 1 cannot be typed (the row vanishes at `0`) | FIXED (`mobile.test.tsx` "typing 0 on the way to 0.5") |
| 9.3-B4 | A finished source blocks a correction of a receipt that already uses it | FIXED (`test_stock_in.py`) |
| 9.3-G1 | The phone hides category, condition and counted figures from the approver | FIXED (`mobile.test.tsx` "a paper shows from which stock to which") |
| 9.3-gap | Return reminder, trend and per-store return status of the mockup; tests of quick out and officer home | FIXED (reminder, trend, tests); return status per store: DEVIATION-RECORDED (D-BR-098) |

Eleven of the new backend tests were run on the code before the fixes and failed there.

Real-browser check at 360x740 (`frontend/e2e/br-phone.spec.ts`, 2 passed): ask, send back, correct, forward to the AEN, approve for less; no page scrolls sideways; sign-in boxes are 48 px. Screens: `docs/reports/screens/phase-9-phone-360x740.jpg`. It also showed chart labels too small to read on the officer home (now six months).

Closing checks (2026-12-25): `br_*` and permission matrix 2,631 passed (33 skipped); the other apps 1,331 passed; core 2,275 passed (2 skipped); frontend 567 passed; `tsc`, ESLint, Prettier, i18n, ruff, black, import rules and `make migrate-check` green; no core file changed. Two tests of the other apps are not green in that run and are not from this phase: `test_the_resolver_list_is_for_those_who_design_chains` (left out by `make test`, UPSTREAM-003) and the speed test `test_500_units_are_issued_in_under_three_seconds` (the machine was busy with another project; run again alone, see below).

After the review (`br-review-phase-9.md`) `br_store`, `br_org`, `br_map` and the permission matrix ran again: 2,082 passed, 32 skipped. `make migrate-check` and `make ledger-verify` green after migration `br_store.0013`.

Speed test, run again alone: 1 passed (2026-12-25).

Verdict: CLEAN
