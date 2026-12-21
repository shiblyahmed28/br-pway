# BR audit: phase 2 (Notifications and OTP)

BR's own file name: `docs/reports/audit-phase-2.md` is Smart Inventory's report, inherited with the fork. Date: 2026-12-21.
Method: one read-only `subphase-auditor` per prompt (2.1 to 2.4), then phase-wide checks, then fixes with a test that fails first.

## Verdict: CLEAN after fixes (human-only items are in TODO.md "Left TBD (audit 2)")

## 2.1 Email and SMS adapters: GAPS, fixed
| Item | Status | Fix |
|---|---|---|
| T1 to T7 and A3 to A8 | DONE | tests listed by the auditor, 38 backend and 4 frontend tests |
| `BR_MAILPIT_HOST` / `BR_MAILPIT_PORT` missing from `.env.example` | FIXED | added |
| `?to=` filter in the view | FIXED | moved to `selectors.sms_outbox(to=)` |
| TODO line for `br.email.cap_reached` out of date | FIXED | ticked |
| A1 / A2 screenshots | DEFERRED, human-only | TODO "audit 2" first item |

## 2.2 OTP service and gate: BUGS, fixed
| Item | Status | Fix and evidence |
|---|---|---|
| S1 plain code kept in `EmailOutbox.subject`/`text` | FIXED | `send_email(..., sensitive=True)` stores a neutral subject and no text, sent or failed. Test `test_a_sign_in_code_is_never_kept_in_the_email_outbox` |
| Lock bypass: four wrong guesses, then let the code expire | FIXED | an expired challenge with wrong guesses counts as failed; checked before every send. Test `test_abandoning_challenges_after_four_guesses_still_locks_the_account` |
| `/br/otp/preference/` was open before the code was entered | FIXED | the gate now exempts only `send` and `verify`. Test `test_the_preference_endpoint_is_behind_the_gate_until_the_code_is_entered` |
| T7c unlock had no button | FIXED | "Unlock code entry" on the Users page; test in `UsersPage.test.tsx` |
| Stale docs (API.md row, MANUALS ORG-9/18, TODO 1.4 item) | FIXED | edited |
| T2c wording not in templates; session binding; logout revoke | DEFERRED / TODO | TODO "audit 2" |
| AC1 sign-in screenshot | DEFERRED, human-only | TODO |
| T3 (403 not 401, every user), T4c, T6b | DEVIATION-RECORDED | D-BR-019, UPSTREAM-002 |

## 2.3 Notification backend: BUGS, fixed
| Item | Status | Fix and evidence |
|---|---|---|
| `attempt()` used `select_for_update` outside a transaction: no e-mail or SMS left the real worker | FIXED | body now runs in `transaction.atomic()`. Test `test_the_dispatcher_opens_its_own_transaction`. Live check in the worker container: an SMS delivery went PENDING to SENT and reached the outbox |
| `docs/modules/br_comms.md` resend permission; duplicate `BR_ADMIN_COPY_EMAIL` row in DEPLOY.md | FIXED | edited |
| T2b events registered centrally, T1/T2c own tables | DEVIATION-RECORDED | D-BR-020 |
| T3a APPROVER from the approval step | DEFERRED | 3.4 / 4.1 (TODO) |
| Scope review | PASS | log, resend, inbox all scoped; out of reach gives 404 |

## 2.4 Notification UI: BUGS, fixed
| Item | Status | Fix and evidence |
|---|---|---|
| Latin digits in Bangla text (matrix count, SMS counter, tries) | FIXED | `localizeDigits`; test `Bangla digits (AGENTS rule 10)` failed before, passes now |
| Bangla wording differed from the mockup (নোটিফিকেশন, ইন-অ্যাপ) | FIXED | bn files updated |
| Bell decision not in DECISIONS | FIXED | D-BR-021 |
| Audit note box | DEVIATION-RECORDED | D-BR-021 |
| Screenshots, manual run | DEFERRED, human-only | TODO |

## Phase-wide checks
- No `print(` and no secrets in br_comms / br_org. i18n parity OK. `makemigrations --check` clean.
- Migrations 0002 and 0003 reverse and re-apply on the dev database.
- Authorization matrix covers the notify and OTP routes (authz tests passed).
- `git diff --stat upstream/master -- backend/core` empty.
