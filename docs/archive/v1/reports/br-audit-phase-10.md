# BR audit, phase 10 (Demo hardening)

Four prompts audited by the subphase-auditor on `fef50ca`, one per sub-phase. All four returned BUGS. Verdict after the fixes: **CLEAN**. 10.3 is judged on D-BR-102 (the owner deploys to the VM by hand).

| Id | Finding | Status |
|---|---|---|
| 10.1-B1 | `seed_br_demo` writes invented opening stock on an installation without demo mode, then stops | FIXED: refused before anything is written; test `test_a_real_installation_gets_no_invented_stock` |
| 10.1-B2 | Demo step 6: the recovered clips wait for the In-Charge; the script and the test end before that | FIXED: the script and the test have the In-Charge's approval, and the test compares the stock before and after |
| 10.1-G1 | After a reset no return is "not submitted", though some are past due | FIXED: `sweep_due(office=)` inside the story; 8 stores show as not submitted on the 25th |
| 10.1-G2 | Values, item lines and category shares differ from the mockup; reset takes 3 min 17 s, not 3 min | ACCEPTED: D-BR-107 |
| 10.1-G3 | An interrupted seed is not completed by a second run, and no document says so | FIXED in the documents (`DEPLOY.md` B5): run it with `--fresh` |
| 10.1-G4 | Demo mode is on in `.env.example`; a real install that keeps it can be emptied | FIXED: warning in `.env.example`; `DEPLOY.md` B2 says `false` for a real install |
| 10.1-T | Tests: demo mode off; one assertion that passes without an audit row | FIXED |
| 10.2-B1 | The mate gets no message when the transfer for their requisition arrives | FIXED: event `br.req.stock_arrived`; test in `test_transfer.py` |
| 10.2-B2 | After the approval the shortage reads 20, not 8 | FIXED: `short_qty`; two tests in `test_requisitions.py` |
| 10.2-M | Script against the screens: steps 1, 2, 9, 10 and sign-in text | FIXED in `MANUALS.md` |
| 10.2-T | Browser tests of steps 3, 5, 6, 7, 8, 9, 11, 12 prove too little | FIXED: each step proves its end; this found seven more faults, below |
| 10.2-S | Screenshots HQ, map and Bangla are missing, others come from an older run; TODO and MANUALS rows claim more than was done | FIXED: pictures retaken in one run on the final code (`1-office` is older: that office exists already; `2-limit` from a repeat of step 2) |
| 10.3-B1 | Section A: the smoke test fails on a clean clone (map file, port) | FIXED |
| 10.3-B2 | The production images carry Smart Inventory's names; on a shared server a build of BR replaces them | FIXED: `deploy/br/compose.prod.yml`. Not started yet, see below |
| 10.3-B3 | Keycloak mail settings: the address given does not exist on the VM | FIXED |
| 10.3-B4 | A real install has no way to get office levels, offices and roles without the demo data | FIXED: `br_setup --structure` (D-BR-106), with a test |
| 10.3-B5 | The command for `FIELD_ENCRYPTION_KEY` does not run on a plain Ubuntu | FIXED |
| 10.3-U | Keycloak console public, double e-mail keys, missing keys, password rule, mock outbox, seed workers, update steps, small gaps | FIXED in `DEPLOY.md` and `.env.example` |
| 10.4-A | ToR note: two false statements (rows "Microservices" and "Audit trail"), six too strong | FIXED; Audit log is in the BR menu now |
| 10.4-D | Module docs: D-BR-099, D-BR-101, quiet messages, seeded km ranges | FIXED |
| 10.4-T | No test names `similar_groups` or `seed_numbers_per_store` | FIXED |
| 10.5-1 | Found by the stricter browser test: a purchase requisition for a category the item may not be held in went up to the DEN, and the delivered items could then not be received | FIXED: refused when saved; test in `test_purchase.py` |
| 10.5-2 | The purchase requisition showed category codes, not names | FIXED |
| 10.5-3 | Map search: a store and its sub-division of the same name looked alike | FIXED: the level is shown |
| 10.5-4 | Choosing English was not saved for people without saved preferences; their messages stayed Bangla | FIXED: D-BR-108; test in `test_hrm.py` |
| 10.5-6 | Direct stock out and the office requisition refused km written as `298/1`, as the script says and the phone accepts | FIXED: `directOutInput.test.ts` |
| 10.5-7 | Direct stock out: a late save brought an issue back as a draft after it was sent | FIXED: test in `DirectOutPage.test.tsx` |
| 10.5-5 | The script did not say that a stock in against a requisition needs its papers | FIXED in `MANUALS.md` |

**Not done:** the production compose files have not been started for BR. The first start on the VM is their first run (D-BR-102); `DEPLOY.md` says so.

## Checks on the final code (2026-12-25)
- Backend: BR apps and authorization 2,664 passed, 33 skipped; core and general tests 2,275 passed; Smart Inventory apps 1,331 passed, 2 failed: the resolver list (UPSTREAM-003, expected in this fork) and the timing test of 500 units, which passes alone.
- Frontend: vitest, tsc, eslint, prettier and i18n parity green.
- Browser: the last full `make e2e-br` had 15 of 16; step 2 failed on a scroll fault of the test helper, was corrected and then passed four times in a row.
- `make migrate-check` OK, ledger verified, no change in `backend/core`.
