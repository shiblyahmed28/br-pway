# Module: Store work

Backend app: `backend/apps/br_store/` · Frontend: `frontend/src/features/br-store/` · Built in: Phase 4 · Status: see TODO.md

## Purpose
Day-to-day store work in an SSAE/WAY: direct stock out (the main real-life flow), stock in (against PR, from project/contract, recovered material, direct), issue against requisitions (office or mobile), return of unused items, recovered material linked to an issue, damage write-off, moving stock between pools, and physical audit. It also holds the store settings: In-Charge enforcement, inspection enforcement, issue limits with escalation tiers, and work types.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.store.issue` | direct out, issue against requisition (SK, SSAE) |
| `br.req.raise_for` | write a requisition on a requester's behalf (SK, SSAE; D-BR-048 (10)) |
| `br.store.receive` | stock in, return, recovered (SK, SSAE) |
| `br.store.approve` | In-Charge approvals of a stock out (SSAE) |
| `br.stock_in.approve` / `br.pool_move.approve` | answer a stock in / a category move (SSAE, AEN, SAEN, DEN) |
| `br.reversal.ask` / `br.reversal.approve` | ask for the reversal of a posted paper (SK, SSAE) / answer it (AEN, SAEN) |
| `br.store.damage` / `br.store.pool_move` | create (SK, SSAE); approvals by chain |
| `br.audit.run` / `br.audit.approve` | count and send a physical audit (SK, SSAE) / approve it (SSAE, AEN, SAEN, DEN) |
| `br.settings.manage` | store settings (Admin) |
| `br.stock.view` | current stock (all roles, scoped) |

## Entities
PostLimit, WorkType, BrIssueInfo, RecoveryLink, SourceBatch, PoolTransfer, AuditSheet/Line. Postings use core stock documents. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
flowchart LR
  A[Keeper or SSAE writes it] --> B{br.approval.direct_out}
  B -- never --> E
  B -- always --> H
  B -- above_limit --> D{each line within limit?}
  D -- within --> E[Code to the SSAE] --> F[post now, challan no]
  D -- over --> G[split into child doc] --> H[AEN/SAEN, and the DEN for a large excess when that is switched on] --> E2[Code to the SSAE] --> F2[post, same challan series]
  E -. not my instruction .-> X[cancelled, the writer is told]
```

## Business rules
1. Enforcement resolution: office override for the transaction type, then the system default `br.enforce.incharge_<txn>`. TXN types: `REQ_ISSUE`, `DIRECT_IN`, `IN_AGAINST_PR`, `IN_PROJECT`, `IN_CONTRACT`, `IN_SECTION_REHAB`, `IN_RECOVERED` (one per stock-in kind, D-BR-048 (9)), `OPENING`, `DAMAGE`, `AUDIT_ADJ`, `RETURN`, `TRANSFER_DISPATCH`, `POOL_MOVE`.
2. Limit check per line by `check_lines` (see "Limits"). Lines within the limit never wait for lines above it; in a direct stock out those move to a child document (`split_parent_id`).
3. Posting is through core posting only. No negative stock. Reserved quantity is held while a document waits for approval.
4. Every issue gets a challan number (the memo number of the store, 14.1) at posting. Over-limit child documents get their own challan number when posted.
5. Direct out needs: receiver (gang member / employee / office use), work type, line side, km from–to (optional for office use), description (goes to B.R.E/1730 "To what work issued").
6. When recovered material is expected, the issue shows a "recovery due" badge until a recovered receipt (grade S/H or U/S, pool SAR by default) is linked or the SSAE closes it.
7. Stock-in variants: `AGAINST_PR` (links PR lines), `PROJECT` / `CONTRACT` / `SECTION_REHAB` (creates or uses a SourceBatch, pool SAR), `RECOVERED` (links an issue), `DIRECT`. Unit rate is required when `br.stock_in.rate_required` is on. Attachments use core files.
8. Unused items go back against the original issue line, at most issued minus what came back or waits. The SSAE agrees (the AEN/SAEN when the SSAE wrote it); then they are free stock again in the category and condition they left from, and no longer count in the monthly limit.
9. Damage is blocked at once and written off after the approval; a count changes the stock only after the approval. A count that finds less than is free ends what is held, the newest first, and names those papers. Items that came back before 13.7 (state "returned") lie on the shelf as surplus: the count moves them to free stock instead of adding them twice (CO-253).
10. Category move posts out of one category and into another in the same office after the approval, with its own challan number.
11. **Who approves what is in one place: `docs/modules/approvals.md` (the rule book, 13.1).** It also holds the reminder, the DEN after some days, the messages to the sender and the reversal. Where a section below says something else about approvals, that page wins.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Direct stock out wizard | /br/out | theme.html#out | /br/direct-out/ |
| Stock in | /br/in | theme.html#in | /br/stock-in/ |
| Requisitions inbox + detail | /br/requisitions | theme.html#reqs | /br/requisitions/ |
| Return / recovered / damage / category move / reversal tabs | /br/returns | theme.html#returns | /br/returns/ …, /br/reversals/ |
| Physical audit | /br/audit | theme.html#audit | /br/audits/ |
| Current stock (6 states) | /br/stock | theme.html#stock | /br/stock/ |
| Approvals inbox (monitoring) | /br/approvals | theme.html#approvals | /br/approvals/inbox/ |
| Store settings | /br/settings (Enforcement, Limits, Chains, Work types) | theme.html#settings | /br/store-settings/ |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.enforce.incharge_<txn>` | true, except for return, damage and pool_move | the SSAE checks first |
| `br.enforce.inspection_transfer` | false | inspection default |
| `br.inspection.min_value` | 500000 | inspect only above value (when on) |
| `br.approver.subdiv` | `either` | AEN / SAEN / either |
| `br.chain.over_limit` | empty | who approves a line above its limit; empty means the AEN/SAEN |
| `br.approval.den_large_excess` | false | the DEN too, for a large excess |
| `br.approval.large_excess_times` | 3 | above how many times the limit an excess is large |
| `br.chain.stock_in` | `[office_in_charge, sub_division]` | every kind of stock in |
| `br.chain.damage` | `[sub_division]` | damage and what came in short |
| `br.chain.pool_move` | `[sub_division]` | category move |
| `br.chain.audit_adj` | `[office_in_charge, sub_division]` | count with differences |
| `br.chain.reversal` | `[sub_division]` | reversal of a posted paper |
| `br.stock_in.rate_required` | true | unit rate mandatory |
| `br.recovery.remind_days` | 3 | remind the keeper about expected recovered material after this many days |

## Limits (13.2)
A limit says how much one person may draw without the AEN/SAEN: a quantity per issue, a quantity per month, or both. It is for a post (mate, keyman, wayman, other) or for one person, for an item or a category, in one store or in every store (`PostLimit`). Above it the paper is not refused, it needs one more yes.

- **One check for all:** `services_limits.check_lines(office, person, lines, at)` answers per line: the limit that counts, what was drawn this month, what is left, above it or not, and why. Direct stock out, requisition, the screens and the phone all ask it. Nobody else may compare a quantity with a limit.
- **Which limit counts:** the first one found: the person and the item, the person and the category, the post and the item, the post and the category. At each place the store's own value comes before the one for every store. None found: the SSAE decides alone.
- **The post** is the staff type of the employee. Everybody who is not mate, keyman or wayman is "other". Office use has no person; it follows the limits of "other" and is counted for the store.
- **Drawn this month** = handed out by direct stock out and by requisition, plus approved and not yet collected, less what came back unused. Papers that still wait and papers that were reversed do not count. The month is the calendar month in Dhaka. What comes back counts in the month in which it was issued. A limit of one store counts that store; a limit for every store counts all of them.
- **Lines under the same limit** are added up. An item with a limit of its own does not use up the limit of its category.
- **Requisition:** a line names no category, so among the categories the item may come from the strictest limit counts. The check is made when the last approver answers: the SSAE may cut the quantity to the limit, then nobody else is asked. Otherwise the same paper goes on to the AEN/SAEN (`registry.register_more_steps`), in the timeline "passed_on". Lines within the limit do not wait for it (13.4, below).
- **Two papers at once:** the row of the person (for office use the store) is locked from the check to the end of the transaction, before any stock is locked.
- **Changing them** (Admin only, each change in the audit log): `services_limits.save_limit`, `remove_limit`, `copy_limits` (the limits of posts only, a person's own stays), and Excel out and in (`services_limits_excel.py`). A file is all or nothing; it adds and changes, never removes; with `?check=1` it only says what it would do.
- **The old limits** (`IssueLimit`: store and item, whoever asked) were copied by migration `0017` as four rows each, one per post. Limits in taka were not copied, `docs/WORKFLOW.md` has only quantities. The old rows stay, nothing reads them (D-BR-129).

Screens: Store settings > Limits, the banner on Direct stock out, the line under each item of a requisition ("Cut to …" for the approver), and the phone (new request, quick stock out).

## Built in 4.1 (store settings)
- **Tables** (`docs/DATABASE.md`): `WorkType`, and `IssueLimit` (not read since 13.2, see "Limits"). A store's own answer is a value of the setting itself since 11.3 (`docs/modules/settings.md`); `OfficeEnforcement` is no longer read.
- **`br_store/policy.py`** (pure decisions plus thin fetchers): `incharge_required(office, txn)`, `inspection_required(office, value)`.
  - An office's answer wins; a null answer follows the system default (`br.enforce.incharge_<txn>`). Inspection is the row `transfer_receive`; it applies only above `br.inspection.min_value` (0: every transfer; an unknown value is inspected).
  - `rulebook.steps` (since 13.1; it was `policy.chain_for`) reads `br.chain.<type>` and puts `office_in_charge` first or takes it out by the store's own In-Charge answer.
  - `br.approver.subdiv` (`aen`/`saen`/`either`) is read by the `sub_division` resolver (`br_org/approvals.py`): one post or any of the two.
- **Screen** `/br/settings/store` (menu: Administration > Store settings): enforcement switches with a per-store overrides table, limits (see "Limits"), approval chains (add, remove, reorder steps; AEN/SAEN/either), work types (add, switch off). The monthly return, OTP and number series sections point to their own settings.
- **Seeds**: six work types (configuration, kept on reset); the Cumilla demo limit on the elastic rail clip: 500 per issue, 4000 per month, for each of the four posts.
- Every change writes an audit entry with old and new values (`br_store.limit.*`, `br_store.work_type.saved`, and core's `settings.value.changed` for switches, the answers of single stores, chains and the approver). Changes of a rule need a reason, and only the Admin makes them (11.3).

## Built in 4.2 (direct stock out, backend)
- **Tables**: `BrIssueInfo` (one to one with a core `StockDocument` of kind STOCK_OUT), `ReceiverParty` (core party of a BR employee). Migration `br_store.0002`.
- **Code**: `services_out.py` (all rules), `chains.py` (one engine workflow per store and chain), `views_out.py`.
- **Flow**: draft (stock held by core reservations, one per line; a shortage is a 400 `insufficient_stock` and nothing is made) -> submit -> lines that need an answer (`br.approval.direct_out`; as delivered those over their limit, `services_limits.check_lines`) move to a **child document** (`split_parent`), the parent keeps the lines within their limit and is READY at once -> OTP -> confirm posts through core (`inventory.stock_out`-style document, permission `br.store.issue`, source type `br.direct_out`, the reservation of each line consumed) and sets the challan number.
- **Open issues** (D-BR-090): the page lists what waits or is approved (`?stage=DRAFT,READY,WAITING_TIER`); an approved one is handed over from there. In a split only the parent expects recovered material.
- **Over-limit chain**: `rulebook.above_limit`, that is `br.chain.over_limit` (AEN/SAEN when it is empty, as delivered) and the DEN for a large excess when `br.approval.den_large_excess` is on. The approvers need `br.issue.approve` (new; held by AEN, SAEN, DEN, ACE, CE). When the last approver says yes the document becomes READY and the issuer hears (`br.direct_out.ready`); the issuer then asks for the code and posts. A rejection releases the hold and cancels the document (`br.direct_out.rejected`); "send back" at either step reopens the draft with the comment and tells the issuer (`br.direct_out.sent_back`). The hold stays. "Issues in progress" shows it with the reason; "Correct and send again" fills the form and sends the same paper (PATCH, then submit). The phone page opens `/br/out?office=&paper=` for it.
- **OTP**: see "Built in 13.3". With `br.otp.direct_out_enabled` off, `otp` answers `{otp_required: false}` and confirm posts without a code. Nothing posts without a code while the switch is on.
- **Challan**: the memo number of the store with an issue number (14.1, `modules/memo_numbers.md`), given inside the posting transaction, written to `StockDocument.reference_no` and `BrIssueInfo.challan_no` (unique with `challan_year`). Two confirms at once: one posts, the other gets 409.
- **Receiver party**: office use maps to the store's org unit party; gang member and employee map to an external-person party made on first use.
- **Audit** (`br_store.direct_out.*` on the stock document): created, updated, submitted, split, over_limit, tier_approved, ready, otp_sent, denied, rejected, sent_back, cancelled, posted (`incharge_approved` only on papers of before 13.3). They are the timeline in the detail answer.

## Built in 4.3 (direct stock out screen)
- **Screen** `/br/out` (menu: Daily work > Direct stock out; permission `br.store.issue`): `DirectOutPage` with `direct-out/` parts `ReceiverSection`, `LineEditor`, `LimitBanner`, `WorkSection`, `ReviewSection`, `OtpModal`, `DoneModal`. Four numbered steps on one page like the mockup; the step bar follows what is filled.
- **Lookups** (`/br/direct-out/stores|lookup|stock`): the item box searches code and both names and lists only items with free stock; category and grade lists hold only what the store has; the live chip shows on hand less held; the limit banner and the "Needs approval" chip come from `POST /br/limits/check/` while the keeper types (the server decides again at submit).
- **Send**: the page makes the draft and submits in one click. The code box opens (one box per person asked), then the challan number. "Later" closes the box and leaves the paper in "Issues in progress"; "Cancel this issue" gives it up. When every line waits for the AEN/SAEN the button says "Send for approval".
- **Autosave**: the form and the chosen item rows are kept in `localStorage` (`br-direct-out-draft:<store>`) as the keeper types; nothing is held in stock until it is sent.

## Built in 13.3 (the code of the SSAE)
- **Whose code** (`br.otp.direct_out_recipient`): `incharge` as delivered: the SSAE of the store, or the person who acts for them (`services_out.in_charge`, from `holders`). Also when the SSAE wrote the paper. `issuer`, `receiver` and `both` (SSAE and receiver) are the other choices; an office-use paper has no receiver. A store without an SSAE: 422 `no_in_charge`.
- **The message** names the receiver, the number of items and the first line, in Bangla, in at most three SMS parts. The SSAE also gets it on the bell with the link to the page (`br.direct_out.code_sent`), unless they wrote the paper.
- **The code** belongs to one paper, holds 5 minutes, 5 tries, one use; a new one after a minute. A right code stands for 5 minutes, for the case that the other one was wrong. When the SSAE changed since the code was sent, a new one is needed. Three failed codes in a row lock code entry of the person it was sent to.
- **Not my instruction** (`deny`, `POST /br/direct-out/{id}/deny/`): only the SSAE of the moment; the paper and what was split off it are cancelled, the hold is given back, the writer is told.
- **Posting** happens in the same transaction as the last check of the stock. When there is not enough, nothing is posted and the message names the item.
- **Receiver**: with a login the message goes to the bell, without one as SMS to the number in the staff list, in Bangla, with challan number and items.
- **Daily list** (`services_daily.py`, 07:30, Celery beat): yesterday's direct stock outs and requisition issues to every AEN and SAEN over the store, on the bell and by e-mail, at most 40 lines. A second run sends nothing twice.
- **Real date** (`BrIssueInfo.real_date`): the day the material left the store, today when left out, never in the future. Stock, limits and reports use it, see "Real date and late entry".
- **One door for stock** (BUG-203, `inventory/services/door.py`): the stock services refuse a BR store for every route outside `/api/v1/br/` and `/api/v1/approvals/` with 403 `br_store_only`. A new route starts closed. `test_stock_door.py` walks through every route of the system.

## Built in 4.4 (stock in)
- **Variants** (`services_in.py`, `br_receipt_info`): `AGAINST_PR` (PR number; `hooks.on_receipt` is called inside the posting transaction, a no-op until 5.3), `PROJECT` / `CONTRACT` / `SECTION_REHAB` (pool forced to S A Return, a `SourceBatch` made or reused), `RECOVERED` (S/H or U/S, linked to a posted issue of the store; posting makes a `RecoveryLink`), `DIRECT`.
- **Value**: each line has a unit rate; value = quantity x rate (the posting carries `unit_cost`). `br.stock_in.rate_required` (default on) makes the rate mandatory for what was bought (`AGAINST_PR`, `CONTRACT`, `DIRECT`); for a project, a section and recovered material it is optional (13.5).
- **Papers**: attached through core's files service with owner type `br_store.stockin` (screen sends them after the draft is made). At least one before submit for every kind except `RECOVERED` (13.5, CO-214).
- **Approval** (13.1, 13.5): the SSAE (`br.enforce.incharge_<kind>`), then the AEN/SAEN (`br.approval.<kind>`), whose yes posts it. Both can be switched per store and kind; with both off the keeper's receipt is posted at once; what the SSAE writes goes to the AEN/SAEN. Engine type `br_stock_in_incharge` (the old name stays, papers point at it); reject cancels, send back returns to draft; the keeper is told each answer (`br.stock_in.approved`, `br.stock_in.rejected`, `br.stock_in.sent_back`). The list of receipts shows the reason and opens `/br/in?paper=<id>` to correct the same receipt; its kind stays and its papers stay attached.
- **Recovery** (`recovery_state`, 13.7): on an issue `{expected, issued, unused, sh, us, received, open, closed, due}`; expected is what the keeper wrote, else the quantity issued; open = expected less unused less received (posted papers only). Due until open is zero or the In-Charge closes the rest with a reason (`close-recovery`). Daily beat `br_store.remind_recovery` (08:00 Asia/Dhaka) emits `br.recovery.due` once per issue after `br.recovery.remind_days` (default 3).
- **Screen** `/br/in` (Daily work > Stock In; permission `br.store.receive`): `StockInPage`, six source radios, header fields per kind, lines with qty / rate / value, three paper slots.
- **Permissions / settings / events**: `br.store.receive`, `br.store.approve` (close recovery), `files.attachment.view|upload` given to the store roles; setting `br.recovery.remind_days`; event `br.stock_in.submitted` (to the approvers, in-app).

## Real date and late entry (13.5, D-BR-132)
`services_dates.py` holds the rules, `RealDate.tsx` the two inputs (day, and the reason when it is late).
- **Two days.** `InventoryTransaction.real_date` is when it happened, `posted_at` when it was entered. `counts_on` is the day it counts on in balances, reports, limits and KPIs: the real date, or the day of posting when that month (or a later one) is submitted. Such an entry carries the remark "late entry, 29 November 2026" (`late_remark`), in Bangla on the B.R.E/1730.
- **Which papers.** Stock in: the day received. Direct stock out: the day the material left. All others count on the day they are posted; a requisition leaves with its code, so that is its day.
- **Refused:** a day to come (`future_date`); more than `br.entry.late_reason_days` (3) days back without a reason (`late_reason_required`); a stock out that would leave less than nothing at the end of any day since (`negative_on_day`, names the first such day). The last one is checked when the paper is sent and again when stock is posted (`posting.check_days`).
- **Monthly limit:** a late stock out uses the limit of the month it counts in, also while it is ready and not handed out.
- **Balance of any day:** `inventory.selectors.balances_on(store_ledger(...), day)`, used by the check, the return, the ledger and the stock register.

## Built in 4.5 (requisitions, issue, collection, return)
- **On core**: the requisition, its lines, approval (engine type `requisition`, chain from the rule book at submit), stock hold at approval and the issue are core's (`apps.workflow`). BR adds `BrReqInfo` (via, gang, work, collector), `BrReqIssue` (challan number, ready, collected) and `BrReturn`. Services in `services_req.py`: `create_requisition`, `submit`, `approve` (quantities per line, never above asked), `send_back`, `reject`, `forward` (engine delegation to the sub-division), `issue` (all or per-line quantities), `mark_ready`, `request_collect_code` / `collect` (all three changed in 13.4), `create_return`.
- **Permissions**: BR roles now hold core's `workflow.requisition.create` (requester, keeper, In-Charge), `.issue` (keeper, In-Charge) and `.approve` (In-Charge, AEN, SAEN, DEN). Setting `workflow.allow_delegation` is on in the seed (forwarding).
- **Stock place**: core holds only from pickable places; the first requisition sent from a store makes its receiving place pickable (D-BR-030).
- **Return** (`services_return.py`, 13.7; before it went into RETURNED without a question): `return_line` (keeper or requester) and `return_issue` (direct stock out) write a `BrReturn` that waits; engine type `br_unused_return`, who answers says the rule book. The yes posts the core return document straight into AVAILABLE, in the category and condition of the issue (`parts`, for several categories). Send back: only the writer corrects (`correct`) or takes it back (`cancel`). `handed_out` is the one place that counts what may still come back.
- **Return from a direct stock out** (`return_issue`, `POST /br/direct-out/{id}/return/`): same way, capped per item by the challan; D-BR-054. An issue with a return that lives cannot be reversed.
- **Screens**: `/br/requisitions` (tabs with counts, list, detail with quantity inputs, approve / send back / reject / forward, ready, issue with the code, "not my instruction", challan, status line, shortage hint) and `/br/returns` (return unused items). Events used: `br.req.created|approved|rejected|sent_back|ready`.

## Requisition from request to stock out (13.4, D-BR-131)
- **Who approves:** the SSAE (approve, less, send back, reject). What the SSAE wrote goes to the AEN/SAEN. With `br.enforce.incharge_req_issue` off at a store, a request within the limit goes straight to the store; lines above it still go to the AEN/SAEN.
- **Lines never wait for each other:** when a line above the limit has to wait for the AEN/SAEN, `_let_go` moves the lines within the limit to a requisition of their own (`BrReqInfo.split_from`), approved at once. Both pages link to each other.
- **Ready:** `mark_ready(actor, org, pk, quantities)` writes down what the keeper has put ready (all that is approved, or less) and tells the requester. Free stock that came in since the approval is held for the paper first, so nobody waits for the 15-minute job. Nothing has left the store yet.
- **The code:** `request_otp` and `confirm` use the check of the direct stock out, `services_code.py`, with purpose `REQ_COLLECT`. The code goes to the SSAE (`br.otp.direct_out_recipient`); `br.otp.req_collect_enabled` off means no code. Only `confirm` posts the issue, gives the challan number and takes the stock out. What was not put ready stays approved for a later round.
- **Not my instruction:** `deny`, only for the SSAE of the store or who acts for them. The items go back, the requisition stays approved, the keeper is told.
- **Status line:** `selectors_status.status_line` gives the steps with date, person, reason and challan number. The web page and the phone only show them.
- **Stock on the page:** serviceable stock only (CO-246); unserviceable items are neither counted nor held for a requisition. A requester sees a word (in stock, low, none), the figure only with `br.mobile.show_qty`.

## Built in 4.8 (current stock and approvals inbox)
- `selectors_stock.stock_view(user, organization, filters)` groups core balances (counting statuses only) by store, item, category and condition. States come from the status's core `stock_state`; free stock is unrestricted less reserved. The scope is `office_qs(user, org, "br.stock.view")` with a warehouse; an `office` filter outside it adds nothing. Value = book value x the grade's `value_factor` (core stores the factor but ignores it, so the factor is applied here, display only). Sanction scale and reorder level come from `br_items` (office row, else default). Export: Excel and a Bangla PDF.
- `selectors_inbox.inbox` reads core's approval inbox (every pending step with the caller in `waiting_on`), adds the store, a detail line (audit, damage and pool move say what they are about) and the waiting time; `POST /br/approvals/{id}/act/` calls the engine's `act`.
- Screens `/br/stock` (`CurrentStockPage.tsx`) and `/br/approvals` (`ApprovalsPage.tsx`, a tab per type).

## Built in 4.7 (physical audit)
- `services_audit.py`, models `AuditSheet` and `AuditLine`. `start` freezes the free-stock quantity of every item, category and condition (one open sheet per store and category). The team enters counted quantities; a difference needs a reason. `submit` sends it up `br.chain.audit_adj` (engine type `br_audit`, permissions `br.audit.run` to work and `br.audit.approve` to approve; In-Charge, AEN, SAEN and DEN hold the latter). Approval posts ONE core adjustment (reason COUNT_CORRECTION): in for a surplus (at the store's average cost, into the place that holds the item, else the receiving place), out for a shortage. Lines not counted or equal post nothing; a sheet with no difference closes without approval.
- The sheet is judged against its own snapshot; `moved` per line (and `moved_count`) warns when the stock changed after the start, so the team recounts.
- **Held stock** (13.7, CO-216): when a shortage is bigger than the free stock, the approval ends holds of the same item, category and condition, the newest first (`_free_up`), and writes them into `released`. The papers stay open; the page names them. A requisition holds stock again as soon as there is some.
- Rails on the printed sheet are in feet and inches (`uom.display_format`).
- Screen `/br/audit` (`AuditPage.tsx`), Bangla count sheet PDF through WeasyPrint (`audit_print.py`).
- Permissions: `br.audit.run`, `br.audit.approve`. Audit entries `br_store.audit.*`.

## Built in 4.6 (damage and pool move)
- **Damage** (`services_move.propose_damage`, `BrDamage`): one report with one or more items (13.7) blocks each quantity at once with a core status change AVAILABLE to DAMAGED (in the places it was taken from), then the chain `br.chain.damage` (engine type `br_damage`, permission `br.damage.approve`, held by In-Charge, AEN, SAEN, DEN) decides. Approval posts a core adjustment out of DAMAGED (reason DAMAGE); rejection or cancel releases the stock. After a send back it stays blocked, and the writer corrects the report (13.1); the corrected lines are blocked with a new document and the photos move to it. Photos are files of owner type `br_store.damage`, added only while the report is not answered. Event `br.damage.submitted`. The core documents are posted as the keeper who reported it, so approvers need no stock right.
- **Pool move** (`pool_move_stock`, `PoolTransfer`): one core POOL_MOVE document with one or more items (out of one pool, into another, same places), one challan number from `br.challan` set before posting. It waits for the chain `br.chain.pool_move` (engine type `br_pool_move`) and holds the stock while it waits or is corrected (13.1).
- **Screens**: `/br/returns` now has tabs Return unused, Recovered (uses the 4.4 receipt), Damage, Pool move. The pool move form is a tab for now: the current stock page (4.8) gets the row action.

## Built in 9.2 (phone app of a requester)
- `selectors_mobile.py` holds the small answers for the phone. A return asked on the phone is the same paper as one the keeper writes (13.7); the SSAE answers it under Approvals.

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.direct_out.submitted` | approver |
| `br.direct_out.approval_needed` | approver |
| `br.direct_out.posted` | receiver (bell, or SMS without a login), SSAE |
| `br.direct_out.code_sent` | the SSAE (in-app): what the code is for |
| `br.direct_out.denied` | the writer (in-app): the SSAE said "not my instruction" |
| `br.stock_out.daily` | AEN, SAEN (bell, push): what left their stores yesterday |
| `br.direct_out.ready` | the issuer (in-app): an over-limit document was approved |
| `br.direct_out.rejected` | the issuer (in-app) |
| `br.direct_out.sent_back` | the issuer (in-app), with the reason |
| `br.stock_in.approved` | the keeper who wrote the receipt (in-app), with the receipt number |
| `br.stock_in.sent_back` / `br.stock_in.rejected` | the keeper who wrote the receipt (in-app), with the reason |
| `br.req.created` | SSAE, SK |
| `br.req.approved` / `rejected` / `sent_back` | requester |
| `br.req.stock_arrived` | requester (bell, push, SMS without the app): the transfer asked for the requisition reached the store (audit 10.2) |
| `br.req.ready` | requester |
| `br.req.raised_for` | requester (a keeper raised a requisition for them) |
| `br.req.return_requested` | who answers it: the SSAE, or the AEN/SAEN (in-app) |
| `br.req.return_accepted` | requester (in-app) |
| `br.req.return_refused` | requester (bell, push, SMS without the app) |
| `br.req.issued` | requester: the items were handed out, with the challan number and the items (14.5, BUG-232) |
| `br.recovery.due` | SK (after N days) |
| `br.audit.submitted` | approver (a stock count with differences waits for a decision) |
| `br.damage.submitted` | approver |
| `br.paper.approved` / `br.paper.sent_back` / `br.paper.rejected` | who sent the paper, for every kind without a message of its own (13.1) |
| `br.approval.reminder` | who is asked, after `br.approval.reminder_days` (13.1) |
| `br.approval.den_may_act` | the DEN, on the day the DEN may answer too (13.1) |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| Barcode scanner | core identification | camera / keyboard wedge | — |

## Open points
- Gate pass for direct out is optional (button on the success screen).

## Approval drawer (Chrome walk 6)
`/br/approvals` opens one document with `?id=` (the approval or the document id; messages and the dashboard use it). `selectors_waiting.waiting` has one reader per document type for the facts and lines; a new approval type needs a reader there, else the drawer shows the inbox row only. A document written by the Store In-Charge skips the In-Charge step, never the next one (`docs/modules/approvals.md`).

## Built with phase 9 (D-BR-097)
- Stock-in list: the "Sources" table corrects a source or marks it finished (`SourceBatches.tsx`).
- Returns, Recovered tab: the In-Charge sees the issues still waiting for old material and closes one with a reason (`OpenRecoveries.tsx`).
- Current stock: "Move" on a row opens the category move filled in (`/br/returns?tab=move&office=&item=&code=&pool=&grade=`), for holders of `br.store.pool_move` at that store.
