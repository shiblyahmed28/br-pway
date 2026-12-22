# BR audit: phase 4 (Store work)

BR's own file name. Date: 2026-12-22.
Method: one read-only `subphase-auditor` per prompt (4.1 to 4.9), phase-wide checks, then fixes with a test. The auditors did not run tests (shared database); the final `make check`, e2e and migrate-check below were run by the main session.

## Verdict: CLEAN after fixes (open items are in TODO.md "Left TBD (4.x)" and "Left TBD (audit 4)")

| Prompt | Auditor verdict | Fixed here | Left (recorded) |
|---|---|---|---|
| 4.1 Store settings | GAPS: no screenshot; no role holds `br.settings.manage` | | screenshot (TODO 4.1); `inspection_required` must be called by 5.1 |
| 4.2 Direct out backend | GAPS: two test gaps | Test: challan on the core transaction and `br.direct_out.posted` delivery (`test_a_posted_issue_carries_the_challan_in_the_ledger_and_tells_the_requester`) | challan race of two documents untested |
| 4.3 Direct out UI | GAPS: e2e and screenshots missing; print is `window.print()` | | e2e blocked by sign-in code gate (TODO 4.3); challan and gate pass print forms (print prompts) |
| 4.4 Stock in | GAPS: screenshot; `_issue_of` accepted an issue that expects no recovery | Fixed with `no_recovery_expected` and test `test_an_issue_that_expects_no_recovery_cannot_be_recovered_against` | screenshot, PR number free text, no cap on recovered qty |
| 4.5 Requisitions | GAPS: entitlement and ready/approved events untested; no list filters or office form in UI; read scope via core selector | Test `test_the_detail_shows_the_entitlement_and_the_ready_event_is_delivered`; D-BR-034 (2) | UI filters, office entry form, `fulfilment._confirm` UPSTREAM note |
| 4.6 Damage and pool move | GAPS: pool move row action; no vitest for two tabs | Two vitest tests for the Recovered and Pool move tabs; D-BR-034 (1); stale API row removed | row action; anyone with the permission can cancel another's report |
| 4.7 Physical audit | GAPS: waiting-sheet cancel and send-back untested; API wording | Test `test_a_waiting_sheet_can_be_cancelled_and_a_send_back_closes_it`; API.md says 400 | approvers cannot open the sheet |
| 4.8 Stock and approvals | GAPS: only unverified runs; waiting clock; menu group | D-BR-034 (3)(4) | comment box, badge, SQL paging |
| 4.9 Review | GAPS: scope matrix not one file; DATABASE.md stale rows | Stale rows removed; scope is tested per module and every route is in the authz matrix (the matrix tests fail on a missing route) | manual TC run by a human; tag at `/phase-done 4` |

## Phase-wide checks
| Check | Result |
|---|---|
| Authz matrix covers every br_store route | DONE: 56 routes, both tables |
| i18n parity en/bn | DONE (519 keys each; `make lint` parity check) |
| No `print(` or secrets in br_store | DONE |
| Migrations | `0001` to `0006` only added, none edited; `make migrate-check` OK |
| DATABASE.md, API.md, module doc match the code | DONE after removing two stale rows and one stale API row |
| Manual test cases in MANUALS.md | DONE (TC-STORE-1 to 30, demo steps 2-6); manual browser run still a human task |
