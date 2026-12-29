# Module: Approvals (the rule book)

Backend: `backend/apps/br_store/rulebook.py` (who approves), `services_waiting.py` (reminders and the DEN), `services_reverse.py` (reversal), `approval_notices.py` (messages) · Engine: `backend/apps/workflow/services/engine.py` · Built in: 13.1

One place decides who approves a paper. Every BR service calls `rulebook.ask(...)`; no view, screen or other service names an approver. The rules come from `docs/WORKFLOW.md`, "Main rules" and "Rules for all approvals".

## The table

`backend/apps/br_store/tests/test_rulebook.py` reads this table and checks every row against the code. Change the rule in `docs/WORKFLOW.md` first, then this table and the code together.

The steps are those with the settings as delivered. `→` is one step after the other, `/` means one of them is enough, `-` means nobody is asked. "Entered by the SSAE" is also true for a person who acts for the SSAE.

<!-- rulebook:start -->
| Paper | Code | Keeper or requester entered | SSAE entered | May approve less | DEN after some days |
|---|---|---|---|---|---|
| Stock in (all kinds, recovered too) | `stock_in` | SSAE → AEN/SAEN | AEN/SAEN | no | yes |
| Direct stock out, above the limit | `direct_out_over` | AEN/SAEN | AEN/SAEN | no | no |
| Requisition | `requisition` | SSAE | AEN/SAEN | yes | yes |
| Purchase requisition | `purchase` | AEN/SAEN → DEN | AEN/SAEN → DEN | yes | no |
| Unused return | `unused_return` | SSAE | AEN/SAEN | no | no |
| Damage write-off | `damage` | AEN/SAEN | AEN/SAEN | no | yes |
| Category move | `category_move` | AEN/SAEN | AEN/SAEN | no | yes |
| Count with differences | `count` | SSAE → AEN/SAEN | AEN/SAEN | no | yes |
| Opening stock | `opening` | SSAE → AEN/SAEN | AEN/SAEN | no | no |
| Transfer that came in short | `transfer_shortage` | AEN/SAEN | AEN/SAEN | no | no |
| Open a submitted month again | `return_reopen` | DEN | DEN | no | no |
| Reversal of a posted paper | `reversal` | AEN/SAEN | AEN/SAEN | no | no |
<!-- rulebook:end -->

Notes
- **Purchase requisition:** above `br.pr.ce_threshold` (20 lakh), or when a rate is missing, the CE is asked after the DEN (13.8).
- **Direct stock out:** within the limit nobody approves; the SSAE confirms it with the code (13.3). `br.approval.direct_out` moves the border: `never` asks nobody, `above_limit` asks the AEN/SAEN for the lines above the limit, `always` asks them for every line. With an answer or without, the code is always needed. A paper that still waited for the SSAE when 13.3 came can be answered as before.
- **Stock in:** both steps can be switched off per store and kind: the SSAE with `br.enforce.incharge_<kind>`, the AEN/SAEN with `br.approval.<kind>`. What the SSAE wrote still goes to the AEN/SAEN. With both off, the keeper's receipt is posted at once (13.5).
- **Transfer release:** no approval. The SSAE of the sending store confirms with the code (13.6). One that waited for the old step can still be answered.
- **Unused return:** the store takes nothing in alone; the return waits for this answer (13.7).
- **Above the limit** (`rulebook.above_limit`): the chain of `br.chain.over_limit`, the AEN/SAEN as delivered. With `br.approval.den_large_excess` on, the DEN too when the quantity is more than `br.approval.large_excess_times` (3) times the limit.
- **Requisition above the limit:** the table shows the steps of a paper within the limit. When the last approver answers and a line is still above it, the AEN/SAEN are asked too, unless one of them has answered already (13.2). The lines within the limit leave for a requisition of their own and wait for nobody (13.4).
- **Requisition with the switch off** (`br.enforce.incharge_req_issue`, per store): the SSAE is not asked, a request within the limit is approved as it is sent. What the SSAE wrote, and lines above the limit, still go to the AEN/SAEN (13.4).

## Rules
1. **Nobody answers their own entry.** Everybody who wrote on a paper is an author: who made it, who changed it, who sent it, who counted. An author is never asked, not as acting person and not as DEN.
2. **Entered by the SSAE:** the SSAE step goes, the next step stays. A paper is never left without a step.
3. **One answer is enough** where two posts share a step (`br.approver.subdiv`: AEN, SAEN or either).
4. **Send back and reject need a reason.** A paper that was sent back is corrected by its writer and sent again. A refused paper is closed.
5. **A smaller quantity** can be approved only where the table says so.
6. **The rules a paper was sent with stay with it.** A changed setting counts for new papers only.
7. **Nobody there:** when a step has nobody who may answer, the paper is not sent and the message names the empty posts.

## Reminder and the DEN
`br_store.remind_and_escalate` runs every hour (Celery beat, minute 20).
- After `br.approval.reminder_days` (1) the people who are asked get a reminder, and again after as many days. This is for every kind of paper.
- After `br.approval.den_after_days` (3) the DEN may answer the AEN/SAEN step too, for the kinds marked in the table. The DEN is told on that day. The AEN/SAEN may still answer. If the DEN wrote the paper, nothing changes.
- The days are counted in full days of 24 hours from the moment the step began. A second run at the same time does nothing.

## Messages to the sender
Approve, send back and reject each reach the person who sent the paper (`br.paper.approved`, `br.paper.sent_back`, `br.paper.rejected`), except where a paper has its own message for that answer (`OWN_ANSWER` in `approval_notices.py`).

## Reversal
A posted paper is never deleted or changed. The store asks (`br.reversal.ask`) with a reason, the AEN/SAEN answers in the approvals inbox (`br.reversal.approve`), and the opposite entry is posted through `inventory/services/posting.py`. The paper gets the stage `REVERSED` and shows the number of its reversal; the request stays in the list.

| Kind | What else is undone |
|---|---|
| `stock_in` | a purchase requisition waits for the supply again; recovered material is due again |
| `direct_out` | the quantity no longer counts in the monthly limit |
| `requisition_issue` | the requisition waits for the items again |
| `return` | the items may come back again |
| `damage` | the write-off and the block, so the stock is free again |
| `category_move`, `count` | nothing more |

Refused: when the stock has gone on since (stock never goes below zero), when items already came back on the issue (reverse those first), a second request while one is open. Opening stock and transfers are not reversed here: a count corrects the first, the second belongs to two stores.

## API
`/br/approvals/…` (inbox and answers), `/br/reversals/…`, `/br/damage/{id}/submit/`, `/br/pool-moves/{id}/submit/`: see `docs/API.md`.
