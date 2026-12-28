# BR review: phase 2 (Notifications and OTP)

Reviewer: `phase-reviewer` agent, 2026-12-22, after the audit (`docs/reports/br-audit-phase-2.md`). SI's own `review-phase-2.md` is a different phase and is not touched.

First verdict: **FAIL** (two blockers). After fixes: all blockers and most "should fix" items closed, tests green (backend 3713, frontend 410).

| # | Finding | State |
|---|---|---|
| B1 | A locked account asking again added a lock row and alerted the admins every time | FIXED: early return when locked, unique constraint (migration 0004), test `test_a_locked_account_is_locked_once_and_the_admin_is_told_once` |
| B2 | Anyone could lock any account through set-password failures | FIXED: only sign-in codes count; `br_otp_unlock` command; test `test_a_stranger_cannot_lock_an_account_through_the_set_password_flow`; D-BR-022 |
| S1 | Channel choice `none` raised KeyError (500) | FIXED, test `test_a_choice_of_none_falls_back_to_the_address_the_person_has` |
| S2 | Codes and links readable in the mock SMS outbox | FIXED outside demo mode (`send_sms(sensitive=True)`), test `test_outside_demo_mode_a_code_is_not_kept_in_the_mock_sms_outbox`; page office scope in TODO |
| S3 | Set-password link leads nowhere until UPSTREAM-002 | TODO (decision: wait or reword) |
| S4 | Latin digits on the OTP screen | FIXED, test in `OtpStep.test.tsx` |
| S5 | Tables overflow at 360 px | FIXED (`scroll x`) |
| S6 | Lock and unlock not audited | FIXED (`br_comms.otp.locked`, `.unlocked`), test |
| S7 | API.md said the preference endpoint is exempt | FIXED |
| S8 | Acceptance evidence (screenshots, manual run) | OPEN, human-only, in TODO |
| S9 | Second recipient without an address dropped from the log | FIXED |
| N1 to N7 | minor | in TODO |

Verdict now: PASS WITH FIXES, fixes applied. Open items for a person are in TODO.md ("review 2", "audit 2").
