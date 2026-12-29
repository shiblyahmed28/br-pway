# Phase 13 audit: store workflows as decided

**Result: NOT FINISHED.** Paused on 2026-12-29. The audit has no verdict yet and phase 13 is not merged.

## Where to resume
Branch `phase/13-workflow`, everything is pushed. Steps 13.1 to 13.8 are closed, each with `make ci`, `make e2e` and a walk in Chrome. Start with `/phase-audit 13` (prompt: `docs/prompts/phase-13-99-audit.md`) and take the list below from the top.

1. **CO-254:** let the officer who orders for a store that is not live write the request in its name. Today `POST /br/transfer-requests/` needs `br.transfer.request`, which only the SSAE and the keeper hold. Places: `RequestListView.post` in `backend/apps/br_transfer/views.py`, `frontend/src/features/br-transfer/RequestForm.tsx` (offers only the own stores) and `TransferPage.tsx` (the button). A live store must still ask for itself. Tests, D-BR line and docs with it.
2. **Walks in Chrome still to do:** TC-TRANSFER-17 (after CO-254; the demo has four stores that are not live, for example Chakaria under the CE East), TC-STORE-38, papers that are sent back and corrected, TC-MOBILE-4, then the full workflow with every role: approve, approve less, send back, correct, reject, late entry, acting person, own entry, no access.
3. **Acceptance:** check every criterion of the prompts 13.1 to 13.8 against the code as it is now.
4. **Stock only through the BR services:** finish the check started below.
5. **Both gates** on the final commit in a clean copy: `make ci`, `make e2e`. Neither has run since the audit fixes.
6. Check the `.md` files once more (REQUIREMENTS, GAPS, STRUCTURE, TOR-COMPLIANCE, KNOWN-LIMITS, API and the module documents were brought up to date on 2026-12-29) and the later prompts, write the verdict here, then merge into `master`, tag `phase-13-done` and push.

## Done so far

| What | Result |
|---|---|
| Gates of step 13.8 | `make ci` on `0ae6271`: 5,009 backend tests passed, 34 skipped, 436 screen tests. `make e2e` on `3ae826c`: 63 of 63 |
| Ledger of the local demo | `ledger_verify`: balances, valuations and cost layers agree with the movements |
| Where stock is posted | First search of the code: no new route found. Still to be checked one by one: `inventory/api/views_stock.py`, `inventory/api/views_documents.py`, `workflow/services/fulfilment.py` and the management commands |
| Transfers in Chrome | TC-TRANSFER-15 and 16 pass |

## Findings

| ID | Finding | State |
|---|---|---|
| CO-253 | Items that came back before 13.7 could not become free stock | fixed, tested |
| BUG-215 | The code page accepted the code of an earlier login | fixed, tested, seen in Chrome |
| BUG-216 | A page left open during an update ended in an error | fixed, tested |
| BUG-217 | English digits beside Approvals on the Bangla screen | fixed, tested; not yet seen in Chrome |
| CO-254 | No way to ask for items for a store that is not live | open, due now (question 1 in `TODO.md`) |
| CO-255, CO-256 | The unit is in English (NOS) in the wording of a transfer order and on Bangla screens | open, for 14.2 and 15.1 |
| CO-257 | A warning above the sanction scale, which docs/WORKFLOW.md does not want | open, for 14.3 |
| CO-258 | New rights reach the roles only after a command by hand | open, for 19.3 |
| CO-259 | Settings in `.env.example` that nothing reads, and no report of server errors | open, for 19.3 |

## State of the demo on this computer
- It runs the build before the fix of BUG-217. Refresh: `docker compose --profile dev up -d --build --wait nginx`, then `docker compose restart backend worker beat`.
- After an update the roles need `python manage.py br_sync_roles`. It was missing here since 13.6, so the CE could not order transfers; it has been run.
- Two demo transfers are under way to Cumilla: `CH/SSAEWAY-LKM/2026/0064` (50 pads from Laksam, dispatched, to be received) and `TRF-2026-000005` (500 clips from Feni, ordered by the DEN, not sent yet).
- One requisition of the demo waits for the SSAE.
