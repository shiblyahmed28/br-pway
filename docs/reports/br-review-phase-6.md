# BR review: phase 6 (independent `phase-reviewer`, 2026-12-23)

Verdict: **PASS WITH FIXES**. No blockers. Reviewed `br-phase-5..37765c8`.

## Should fix: all fixed in the close commit (with a test)
| # | Finding | Fix |
|---|---|---|
| S1 | The anonymous verification page printed a person's name and post | the page prints an office only (`to_public`); test asserts the name is absent |
| S2 | Excel formula injection (`=...` in a voucher or name) and control characters broke the export | `export.as_text`, `export.safe_row`; used by both Excel writers |
| S3 | The due-date sweep could overwrite a submit and unlock the month | the row is re-read under lock and only DRAFT or CHECKED rows change |
| S4 | English stage and kind labels on Bangla papers | `labels.py` (Bangla map, English fallback) |
| S5 | `sent_to` listed people who had no address | SKIPPED deliveries are left out |
| S6 | Return papers were built for anyone named by a queued mail | the recipient's reach is re-checked, else `AttachmentGone` |
| S7 | A scheduled period report covered "this month so far" | `period_for()`: yesterday, last 7 days, or last month by frequency |
| N2 | Year 9999 gave a 500 | years limited to 2000..2100 |
| N9 | One failing schedule stopped the rest | caught per schedule, marked ERROR |
| N10-N12 | A vacuous assertion, DATABASE.md missing `NO_EMAIL`, dead code | fixed |

## Left TBD (not fixed; logged in TODO.md "Left TBD (review 6)")
N1 error states on the report and return pages, N3 `to` before `from` gives a silent empty report, N4 "Issues" counts ledger lines not challans, N5 mixed units are added into one total, N6 the code printed on the B.R.E/1730 cannot be verified, N7 codes depend on `SECRET_KEY`, N8 replay check before the row lock in requisition issue.

## Verified OK (from the reviewer)
Office scope on every route; verification code is an HMAC with constant-time compare; HTML and Word output escape user text; the month lock runs in the posted hook and again on post of a saved draft; re-open goes through the approval engine; no core file changed; no secrets or `print`; migrations only add; i18n parity; docs match the code.
