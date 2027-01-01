# Decisions: BR P-Way MMS

`docs/WORKFLOW.md` holds what was decided with Shibly and wins over everything here. This file records the smaller choices of the build: libraries, patterns, details the workflow leaves open. Never delete an entry; mark it superseded.

The numbers `D-BR-001` to `D-BR-111` in code comments belong to the first build. Their texts are kept with the first build's documents (see `docs/STRUCTURE.md`); they are history, not rules.

## Template
```
### D-BR-NNN: <title>  (YYYY-MM-DD) · Status: accepted | superseded by D-BR-NNN
Context: … Decision: … Why: … Consequences: …
```

---

### D-BR-112: The browser tests have a stack of their own, in memory  (2026-12-28) · Status: accepted
Context: 11.1 asks for browser tests that never touch the demo on the machine.
Decision: `docker-compose.e2e.yml` lies over the normal file as project `br-pway-e2e`. The database, Redis and the files live in memory, no port is opened, and the settings come from `deploy/e2e/e2e.env`, never from `.env`. Playwright runs in the official image in the network of Nginx, so the browser sees `http://localhost`. The few tests that prepare data with Python send it to a small service that exists in this stack only.
Why: nothing can be left behind or mixed up, two stacks can run side by side, and a clean clone needs no setup.
Consequences: the image tag and `@playwright/test` must have the same version (a test checks it).

### D-BR-113: The small demo keeps the whole office tree and a neighbour  (2026-12-28) · Status: accepted
Context: 11.1 names three stores: Rajbari, Kushtia and Kashiani. All three are under one AEN/SAEN, and Kashiani is a proposed store, which stays empty until its opening stock is entered.
Decision: the e2e profile makes all offices of the organogram (without stock or people) and gives a little stock to a fourth store, Jashore, which is under another AEN/SAEN of the same DEN.
Why: without a store outside the sub-division, no browser test could prove that a person does not see it, and the organogram tests need the real chart.

### D-BR-114: Tests copy one migrated database  (2026-12-28) · Status: accepted
Context: migrating from zero takes over two minutes of Python, and every pytest worker did it.
Decision: `core/common/testing_db.py` migrates a template once per set of migration files; each worker copies it. `scripts/e2e.sh` keeps the migrated empty database as a file in `.cache/`.
The permission table is filled once for each worker, and a test file stays on one worker (`--dist loadfile`), because most files share one seeded organogram.
Why: the same database in a second; `make ci` went from 42 to 21 minutes on the same machine. A changed migration or package lock makes a new template, and `make migrate-check` still migrates from zero in every `make ci`.

### D-BR-115: Playwright 1.66.1  (2026-12-28) · Status: accepted
Context: `@playwright/test` was 1.66.0, the official image on the machine is 1.66.1, and both must be equal.
Decision: the package is raised to 1.66.1. Why: a patch release; it changes only the browser tests.

### D-BR-116: New names for new installs, an install that runs keeps its own  (2026-12-28) · Status: accepted
Context: 11.2 gives the database, the Keycloak realm and its clients BR names. These are written into the data once, when an install first starts, and `.env` of a running install still holds the old ones.
Decision: the defaults and `.env.example` have the new names (`br_pway`, realm `br-pway`, clients `br-web`, `br-api`, `br-admin`). Compose now hands the names in `.env` to the realm file, the web app and the health check as well, so nothing assumes a name. Backup and restore take the database name from the running database.
Why: no data is moved or renamed for a word nobody sees, and Keycloak goes away in 12.2.
Consequences: a running install needs no change as long as `.env` keeps its lines `COMPOSE_PROJECT_NAME`, `POSTGRES_*`, `DATABASE_URL` and `KEYCLOAK_*`.

### D-BR-117: What was removed from the old base, and what stays  (2026-12-28) · Status: accepted
Context: 11.2 asks to remove old screens, and backend code only where nothing of BR needs it.
Decision: removed: labels, scan sessions, identification policies, base dashboards, reports, snapshots, header search and custody, with their routes, jobs, permissions, settings, texts and tests. Kept: entitlements (13.2 needs them), imports (the item master uses them) and the base API behind the BR services. The tables of the removed parts stay, because migrations are never deleted. The list is in `docs/STRUCTURE.md`.
Why: the tables were empty in the demo apart from three default label templates, and code nobody uses still has to be kept safe.
Consequences: the search box in the header is gone. It opened only old pages, and the mockup has none.

### D-BR-118: Old message links are turned into the new page  (2026-12-28) · Status: accepted
Context: messages already sent point at `/requisitions/<id>` and `/transfers/<id>`, pages that no longer exist.
Decision: the page table sends these two on to `/br/requisitions?id=<id>` and `/br/transfer`. New messages carry the BR address.

### D-BR-119: One table for settings, with a history  (2026-12-28) · Status: accepted
Context: 11.3 asks for a reason, the old and new value, the person and the time of each change, and for the rules of a past moment.
Decision: `SettingChange` keeps one row per change beside `SettingValue`. `setting(key, office, at)` reads the value of the store, then the general value, then the default; with `at` it follows the history. The approval instance keeps the rules it started with as JSON. The column `item_id` of `SettingValue` stays unused: limits and reorder levels per item have tables of their own, which can be searched and checked.
Why: the audit log is made for reading by people; asking it for the value on a day would be slow and unsafe.

### D-BR-120: `OfficeEnforcement` is copied and kept  (2026-12-28) · Status: accepted
Context: the answers of single stores had a table of their own.
Decision: migration `br_store.0014` copies each answer, with its reason, to the value of the same setting for that store. The table and its rows stay, and no code reads them.
Why: nothing is lost if the copy ever has to be checked; dropping a table with data is Shibly's word.

### D-BR-121: Rules that never bend are not settings, and only the Admin changes the rest  (2026-12-28) · Status: accepted
Context: docs/WORKFLOW.md lists what can never change, but three of these had a switch.
Decision: removed `workflow.allow_self_approval`, `inventory.allow_negative_stock` and `br.return.lock_on_submit`; the code always refuses. Removed `br.ui.default_theme`, which nothing read. The DEN template no longer holds `br.settings.manage`, and the server refuses a right that covers only some offices.
Consequences: a stored value of a removed setting is ignored. Migration `br_org.0008` takes the right out of the DEN roles and their template on an install that runs.

### D-BR-122: Two defaults wait for the step that builds them  (2026-12-28) · Status: accepted
Context: docs/WORKFLOW.md sends codes by SMS, and the stock-out code to the SSAE.
Decision: `br.otp.channel` stays `email` until 12.1 (CO-227) and `br.otp.direct_out_recipient` stays `issuer` until 13.3 (CO-228).
Why: SMS is a mock here and there is no real key, so nobody could sign in; the SSAE step of stock out is built in 13.3.

### D-BR-123: Our own login beside Keycloak until 12.2  (2026-12-28) · Status: accepted
Context: 12.1 builds the login, 12.2 connects the web app and removes Keycloak.
Decision: a new app `br_login` with its own tables. Its sessions also appear in the base list of sessions, so "Sign out everywhere" ends them. The website gets a random token in a cookie, the phone two random tokens; the server keeps only hashes. No JWT: ending a session counts at once.
New package: `argon2-cffi`, which Django needs for Argon2 (asked for in the prompt).
Small choices: wrong passwords and wrong codes are counted together; a website session lasts at most 10 hours, as before; one login per phone and person; a new password also ends the phone logins, because docs/WORKFLOW.md says all other sessions.

### D-BR-124: Codes go by SMS, but by e-mail while there is no SMS provider  (2026-12-28) · Status: accepted
Context: docs/WORKFLOW.md sends codes by SMS. Without a provider key the SMS only lands in the mock outbox.
Decision: the default of `br.otp.channel` is `sms`. While nobody has chosen a channel and `SMS_PROVIDER` is `mock`, e-mail is used. A chosen `sms` is always followed.
Why: nobody could sign in otherwise, the Admin neither. Replaces the first half of D-BR-122.

### D-BR-125: Our login is the only one; the old accounts stay untouched  (2026-12-28) · Status: accepted
Context: 12.2 removes Keycloak and connects the web app. It replaces the "until 12.2" part of D-BR-123 and the Keycloak part of D-BR-115.
Decision:
- `LoginAuthentication` is the only authentication class. Fields named after the old server get neutral names by migration (`external_id`, `event_id`, `session_key`); their values stay.
- The database `keycloak` of an install that runs is not deleted. Nobody reads it. Dropping it is Shibly's word (`docs/DEPLOY.md`, "Updating an install made before 12.2").
- Mobile numbers are stored as `01XXXXXXXXX`; only the SMS gateway gets `+880…`. A person with an open login must have a number, and the server refuses a number that somebody else logs in with. An employee without a login may have none.
- The message about a new login names the page `/login/first` and holds no link with a secret: the code to the own phone is the proof.
- Gone without replacement: `POST /users/{id}/reset-password/` with its permission, the settings `br.otp.login_enabled` and `br.otp.mobile_signin_enabled`, `BR_OTP_GATE`, the package PyJWT and `oidc-client-ts`. docs/WORKFLOW.md asks for the code at every login, so there is no switch that turns it off.
- The demo password is `Demo@BR-12345`: the Admin needs 12 characters. The seed sets it again at every run, and only in demo mode.
Why: one way in is easier to check than two, and nothing that could still be wanted is lost.
Consequences: everybody does the first login once. Until then nobody can log in, so SMS or e-mail must work before the update.

### D-BR-126: Shown names, store states and acting persons  (2026-12-28) · Status: accepted
Context: 12.3 builds the parts of docs/WORKFLOW.md on names, going live and acting persons. These details were not written there.
Decision:
- The shown name is stored beside the place, not made at every read: search, sorting, exports and the base tables need it. `naming.py` writes it, and a change of `br.store.name_format` rewrites every store. A role is called "Store Keeper, SSAE/WAY-Rajbari".
- Migration: a store with any stock paper is live, a store without one is in preparation. An import of the organogram never changes a state. A closed store that opens again is in preparation. A store in preparation takes its opening stock and nothing else.
- The demo seed turns its stores live itself, in demo mode only.
- Acting posts are SSAE, AEN, SAEN and DEN. The Admin or whoever holds or acts for the post one level up names the person, for whole Dhaka days. A row that was ended early frees the days after it. Rows are never deleted.
- The absent person can log in, read and write papers, but not answer approvals of that post; a paper they write waits for the acting person. Nobody answers their own paper, also not while acting.
- In a store without a keeper the SSAE does the keeper's work, also the check of the monthly return; with a keeper the SSAE does not check it.
- The panel "Going live" sits in the office card, not on a page of its own.
Why: one place decides each question, and nothing starts to move stock by accident.
Consequences: after the update `br_sync_roles` must run, and the Admin turns the waiting stores live.

### D-BR-127: One rule book for all approvals  (2026-12-28) · Status: accepted
Context: 13.1. Seven services each had their own idea of who approves, and three of them let the SSAE's own paper through. `docs/WORKFLOW.md` has the rules; these details were not written there.
Decision:
- `br_store/rulebook.py` decides, `docs/modules/approvals.md` holds the table, and a test compares the two. Replaces D-BR-088 (the In-Charge's own paper was approved at once) and `policy.chain_for`.
- Everybody who wrote on a paper is an author and is never asked, also not as acting person or DEN.
- The reminder comes for every kind of BR paper and again after as many days. The DEN may answer after `br.approval.den_after_days` only for the kinds docs/WORKFLOW.md names. Days are 24 hours from the moment the step began. The job runs every hour.
- A paper that was sent back keeps its hold or block. A corrected damage report blocks the new quantity with a new stock document, so its id changes.
- The SSAE step stays for a keeper's direct stock out and transfer release until the code goes to the SSAE (CO-248).
- The engine name `br_stock_in_incharge` stays: papers and old messages point at it.
Consequences: every stock in and every category move now waits for the AEN/SAEN. After the update `br_sync_roles` must run (new permissions).

### D-BR-128: How a posted paper is undone  (2026-12-28) · Status: accepted
Context: 13.1 asks for reversal: the store asks, the AEN/SAEN approves, both papers stay visible.
Decision: one table `ReversalRequest` for all kinds. The yes of the AEN/SAEN posts the opposite entry through `posting.py`; the paper becomes `REVERSED` and shows the number. Refused when the stock has gone on or items came back on the issue. Not for opening stock (a count corrects it) and transfers (they belong to two stores).
Why: nothing is deleted, and stock never goes below zero, also not backwards.

### D-BR-129: Limits per post and person in a table of their own  (2026-12-28) · Status: accepted
Context: 13.2. The first build had limits per store and item, for direct stock out only, in quantity and taka, with tiers. `docs/WORKFLOW.md` ("How limits work") wants them per post and person, in quantities, for both routes.
Decision:
- New table `PostLimit`; `services_limits.check_lines` is the only comparison. The old quantity limits are copied for all four posts, so nobody may draw more or less than before. `IssueLimit` keeps its rows, unread. Replaces the tiers, the limits in taka and D-BR-078 (stock without a cost).
- Not built on the entitlements of the base: they know a role or a person, but not a post, a store, a category or a direct stock out.
- The DEN is asked for a large excess only when `br.approval.den_large_excess` is on. "Large" is a new setting, `br.approval.large_excess_times`, 3 as delivered: the old limits had the same step.
- Office use follows "other" and is counted for the store. What comes back unused counts in the month in which it was issued.
- A requisition names no category: the strictest limit among the categories the item may come from counts.
- A requisition is checked when the last approver answers, not when it is sent, because the SSAE may cut it. Until 13.4 splits by line, the whole paper goes on.
- Excel never removes a limit, and one wrong row stops the file.
Why: one rule for every way out of the store, and a figure nobody can get around by taking the other route.
Consequences: after the update the migration prints how many limits moved.

### D-BR-130: The code of the SSAE replaces their approval of a direct stock out  (2026-12-29) · Status: accepted
Context: 13.3. In the first build the SSAE approved a keeper's stock out, and then the keeper got the code on their own phone. `docs/WORKFLOW.md` wants one step: the code goes to the SSAE. These details were not written there.
Decision:
- `br.otp.direct_out_recipient` is `incharge` as delivered; `both` means SSAE and receiver. The switch `br.enforce.incharge_direct_out` is gone. The approval type stays known, so papers that were waiting can be answered. Closes CO-228 and CO-248 for the stock out.
- Whoever may issue at the store may type the code. The right code counts, not who types it.
- A code is worthless when another person became SSAE (or acts for them) after it was sent.
- "Later" keeps the paper and its hold; only "Cancel this issue" gives it up. Before, closing the box cancelled the paper, which does not fit when the code comes from somebody else.
- "Not my instruction" cancels the whole paper, with the part that waits for the AEN/SAEN.
- The "main item" in the message is the first line.
- On the challan the SSAE whose code let the stock go stands at "Store In-Charge", with their stored signature, as the approver did before (D-BR-093).
- The daily list covers direct stock out and requisition issues. Transfers are left out: the AEN orders them.
- `real_date` is stored and shown from now on; it counts for stock, limits and reports from 13.5 (CO-251).
- BUG-203: the check sits in the stock services, not in the single endpoints, and asks which route the request came by. Closing endpoints one by one would leave a new one open.
Why: the SSAE confirms with one call, and nobody can take stock out without them knowing.
Consequences: a store without an SSAE cannot issue; the message says so. Wrong codes typed by a keeper count for the SSAE's code entry: three failed codes in a row lock it until the Admin opens it.

### D-BR-131: A requisition leaves the store like a direct stock out, and its lines do not wait for each other  (2026-12-29) · Status: accepted
Context: 13.4. In the first build the keeper issued first and the requester's code came later; one line above the limit held up the whole paper. These details were not written in `docs/WORKFLOW.md`.
Decision:
- When a line above the limit must wait for the AEN/SAEN, the lines within the limit move to a new requisition with its own number, approved at once. The waiting paper keeps its number and its approval.
- With the switch of the SSAE's approval off, the SSAE's own requisition still goes to the AEN/SAEN: nobody approves their own entry.
- The code goes to the SSAE. The collector or requester gets one only when `br.otp.direct_out_recipient` is `both`.
- "Items are ready" moves no stock. The stock goes down with the code, together with the challan. Issues of the first build that were never collected count as handed out, because their stock left at the issue.
- "Not my instruction" undoes only the preparation. The requisition stays approved, because the approval was given separately.
- Unserviceable stock is neither counted nor held for a requisition (CO-246).
Why: one way out of the store, one check, and nobody waits for another person's line.
Consequences: one request can have two numbers. The pages link to each other.

### D-BR-132: A paper has three days: when it happened, when it was entered, and the day it counts on  (2026-12-29) · Status: accepted
Context: 13.5. `docs/WORKFLOW.md` says that reports use the real date and that a late paper of a submitted month goes into the current month. These details were not written there.
Decision:
- The ledger keeps `real_date`, `posted_at` and `counts_on`. `counts_on` is the real date, or the day of posting when that month is submitted. All balances, reports, limits and KPIs read `counts_on`, so no report has to know about submitted months.
- When a later month is submitted but an earlier one is not, a late paper of the earlier one also counts today: it would change the opening of a return that is already sent.
- When the current month is submitted as well, the paper is refused, as before.
- "Negative on any day" means at the end of a day, per item, category and condition of the store.
- Only stock in and direct stock out ask for a day. A requisition counts on the day of its code. Reversals count on the day they are made.
- The rate is needed for what was bought (purchase requisition, contract, direct) and optional for the rest.
- With both approvals of a kind switched off, a receipt of the keeper is posted at once. One written by the SSAE still goes to the AEN/SAEN.
- What was posted before this step counts on the day it was entered. The returns of those months were made with it.
- The nightly job makes the dashboard figures of the days again that a late paper changed.
Why: one stored day keeps every figure the same everywhere, and a return that was sent never changes.
Consequences: one more date and index in the ledger. The migration fills it for all old rows.

### D-BR-133: A transfer has lines, one officer over both stores, and the code of the sending SSAE  (2026-12-29) · Status: accepted
Context: 13.6. `docs/WORKFLOW.md` says who orders and what happens to short or damaged items. These details were not written there.
Decision:
- A request is sent on by the officer it waits for: AEN/SAEN to DEN, DEN to CE, CE to the CE of the other zone. The other zone sees it only then. All their names are printed on the challan.
- "CE" means CE or ACE of the zone, as with purchases.
- The code of the sending SSAE is always asked for. There is no setting for it, and the setting about whose code counts for a direct stock out does not apply.
- Damaged and short items are both written off when the AEN/SAEN agrees. Refused: the store counts again. What was found goes into stock, and with nothing missing nobody has to approve.
- A transfer to a store that is not live leaves the books when the signed challan is attached. The new store counts the items in its opening stock, so they are never counted twice.
- Only live stores are offered and can send.
- Every stock out, order and reservation of a store takes one lock of that store, so two people cannot promise the same last piece.
- An order that waited for the old release step can still be answered, or the keeper asks for the code instead.
Why: one function decides who orders, and the same code step protects every way out of a store.
Consequences: orders from before 13.6 became orders with one line. The address `shortage-resubmit` is replaced by `recount`; the event `br.transfer.dispatch_waiting` and the setting `br.enforce.incharge_transfer_dispatch` are gone.

### D-BR-134: An unused return waits for the SSAE; damage and moves take several items; a count ends what is held  (2026-12-29) · Status: accepted
Context: 13.7. The table "Other store work" in `docs/WORKFLOW.md` says who starts, who approves and what comes out. These details were not written there.
Decision:
- Unused items go back to the category and condition they left from. Nobody chooses a condition any more; items that came back damaged are reported as damage afterwards.
- A return asked on the phone and one the keeper writes are the same paper, with the same answer. Requests from the phone that nobody had answered before this step went back to their writer with a note.
- Until the SSAE agrees the items count as handed out, also in the monthly limit.
- The expected quantity of old material is what the keeper wrote, else the quantity issued. Unused items lower what is open.
- Photos of damage are offered, not required. After the answer none can be added.
- A count that finds less than is free ends held stock, the newest hold first, and names the papers. A hold is ended whole; a requisition holds again by itself what is still there.
- The writer of a count may be the keeper or the SSAE; opening stock stays as it was built, and a mistake after the lock is corrected by a count.
Why: one paper for one thing, and the stock figure is never higher than what the team found.
Consequences: the addresses `/br/return-requests/…` and the table behind them are gone. Items that came back before this step lie in the state "returned"; see CO-253.

### D-BR-135: What a store is offered to buy, and when the CE decides  (2026-12-29) · Status: accepted
Context: 13.8. `docs/WORKFLOW.md` says the SSAE starts a purchase requisition and the CE decides above BDT 20 lakh; the prompt gives the formula of the suggestion. These details were not written there.
Decision:
- Use is what left the store in the last 90 days by stock out, less what came back unused. Transfers to other stores are not use. Monthly use is a third of it.
- Stock is what is free. U/S material does not count, S/H does.
- "Already asked" is what waits for an answer or for supply; a draft does not count, so two drafts can ask for the same.
- The rate offered is that of the last receipt with a rate, in any store. Without one the box stays empty. A rate of 0 is a missing rate.
- At exactly the amount the CE is not asked, only above it. The steps are fixed when the requisition is sent: when the AEN or DEN cuts it afterwards, the CE is still asked.
- One reason is written for the whole requisition, not one per item as in the mockup, because that is what is stored.
- The keeper loses the right to start one, in existing installs too. Drafts a keeper wrote stay and the SSAE sends them.
Why: the suggestion never hides a missing fact, and a large purchase cannot slip past the CE.

### D-BR-136: Who asks for a store that is not live, and imports use the same door  (2026-12-31) · Status: accepted
- `docs/WORKFLOW.md` lets items go to a store that is not live, but such a store has no users to ask. The officer who orders for it (AEN/SAEN, DEN, CE or ACE, also an acting one) writes the request in its name. Only stores that are proposed or in preparation; a closed store gets nothing, a live store asks for itself.
- A request written by a DEN or CE waits for that officer and not for the AEN/SAEN below. The same person may write and order it: an order is an instruction, not an approval, and the SSAE of the sending store still confirms with the code.
- The jobs of the old import page count as calls from outside, so they are stopped by the stock door like every other old route (BUG-218). Opening stock is entered on its own page, with its Excel file and its approvals.
Why: the rule in WORKFLOW.md could not be used, and stock may change only through the BR services.

### D-BR-137: Frontend and backend tests take turns  (2026-12-31) · Status: accepted
Context: `make check` ran vitest beside pytest, each on every core. On a busy machine the long form tests ran out of time twice (BUG-224).
Decision: lint and the frontend tests run first, then pytest. The import speed test carries the mark `timing` and runs alone.
Why: the time limits stay as they are and mean something. Cost: about five minutes more in `make ci`.

### D-BR-138: A memo number is unique together with its year  (2026-12-31) · Status: accepted
Context: `docs/WORKFLOW.md` lets the issue number start again on 1 January and also says a number is never used twice. With the same file number, `….২৩.১` comes back every January, and the database refused a repeated challan number: the first stock out of a new year would have failed.
Decision (Shibly, 2026-12-31): number and year together are unique. The date on the paper tells the two apart, and the QR check holds the year.
Not chosen: a new file number for every store each year, or no restart.

### D-BR-139: When a paper gets its memo number, and when it is cancelled  (2026-12-31) · Status: accepted
- One main number per store covers the four papers; a kind of paper may have its own. Kinds with the same number share one counter.
- A transfer order takes its number from the sending store, because the officer who orders has no memo number.
- A monthly return gets its number when it is submitted. Re-opening cancels it, and the next submit takes a new one.
- The year is that of the day the number is given, in Dhaka, also for a late entry.
- A move between stock categories is none of the four papers and keeps its own number series. Papers from before keep their number.
- A live store without a memo number writes no numbered paper until the Admin has set one.
- Demo numbers: Tongi has the number of its real challan, the office part of the others is made up.

### D-BR-140: Original, copy, signatures and number of a challan and its gate pass  (2026-12-31) · Status: accepted
Context: step 14.2 asks for the layout of the mockup, a random key in the QR code, "copy" on a reprint and a gate pass with the same number. Some details were open.
- The original is the first print by the Store Keeper or SSAE of the store that wrote the paper. Anybody else gets a copy and does not use up the original.
- The three places are those of the real Tongi challan: receiver, representative, supplier. The supplier is the SSAE whose code let the items go. This replaces D-BR-048 (11), which also printed the Store Keeper. The first build's emblem, item code and stock category are not on the mockup and are no longer printed.
- The gate pass has the number of its challan. A number of its own only when the Admin set one for the kind "gate pass" (D-BR-139 gave it a new number every time).
- The key is 128 random bits in `br_reports_paperprint`. Codes printed before still open, because printed papers cannot be changed.
- A wrong key gives a "not found" page (404) to everybody. The route is therefore in the list of public routes of the permission tests; the key is its guard.

### D-BR-141: Details of the B.R.E/1730 print  (2026-12-31) · Status: accepted
Context: step 14.3 rebuilds the form from the mockup. These details were open.
- All five categories are printed, also one with nothing in it, so nobody asks whether a page is missing.
- The scale is the figure itself (65, 60, 50), not a percentage. A scale of the item or store wins over the one by condition. The made-up scales of the demo items are no longer seeded.
- Differences from the mockup: the district and the memo number stand under "B.R.E/1730" (BR's form has the district, 14.1 added the memo number), signers are printed by name, and a check code is at the end. New items say "নতুন" where the mockup has "New", because BR papers are in Bangla. The closing balance is not bold. Mockup and print side by side: `docs/audits/phase-14-bre1730.png`.
- Our internal issue and receipt numbers are printed only when there is no challan or voucher.
- `/br/reports/bre1730/` and the setting `br.stock.over_sanction_warn` are removed (CO-261, CO-257).
- A request may take 120 s instead of 30 s, for a very busy month.
- The backend image holds its libraries compiled (`UV_COMPILE_BYTECODE=1`). It is 0.1 GB larger, and a new process no longer spends seconds of its first requests on compiling (BUG-226).
- Every PDF is written by `core/common/pdf.py::write_pdf`. It moves a position step that WeasyPrint puts at the end of a text instruction to the next one, because the PDF engine of Chrome drops it (BUG-227). A test refuses another way of writing a PDF.

### D-BR-142: Versions, receivers and jobs of the monthly return  (2027-01-01) · Status: accepted
Context: step 14.4. docs/WORKFLOW.md says what happens; these details were open.
- The files of a submitted return are made by the worker right after the submit, not while the SSAE waits: a busy store takes up to a minute. They are always made before the month can be opened again.
- Returns submitted before this step get a version as well. Its files come from the ledger of the locked month. What was sent before an earlier re-opening was never stored and cannot be brought back.
- Papers that wait no longer stop the check (this replaces that part of D-BR-048 (14) and D-BR-101, as docs/WORKFLOW.md wins). Papers of earlier months are listed too, and approved stock outs that were not handed out.
- A level taken out of `br.return.recipients` gets nothing of a submitted return. It still reads in the app that a return is missing, without the draft by mail. At least one level stays on.
- The notification matrix still decides the channel. Both must say yes.
- Older months a store missed are drafted from its first return, or the month it went live. Last month is drafted for every live store, as before.

### D-BR-143: Push, SMS and e-mail: who has the app, what a push says, the SMS limit  (2027-01-01) · Status: accepted
Context: step 14.5 builds "Messages" of docs/WORKFLOW.md. These details were open.
- A person "has the app" when one of their phones reported in during the last 60 days and push can reach it. A mock push beside a real SMS gateway does not count, or people would hear nothing. When Firebase reports that the app is gone from the last phone, the SMS goes after all.
- SMS goes to people without the app only for the events of the table in docs/WORKFLOW.md. All other events are bell and push. The Admin can switch SMS on for more.
- E-mail is off for approvals and papers, as the table names e-mail only for the monthly return. It stays on for a return that is missing, scheduled reports and the welcome of a new user. The Admin can switch it on again; switches the Admin had already changed were not touched.
- The Store Keeper is no longer told of low stock: the table names the SSAE and the AEN/SAEN.
- A push has a short text of its own per group of events, without names, items or quantities. The Admin may change the words but cannot put values into them.
- SMS are counted in parts, because the gateway charges per part. Default limit 1000 parts a day, warning at 80% once a day. Above it, a message is not sent later either: the bell has it. Codes and login links always go and are counted.
- Firebase is called directly over HTTPS with the existing `cryptography` package; no new package.
- BulkSMSBD, MiM SMS and SendMySMS are removed (CO-209). They never sent anything.

### D-BR-144: The shell, one theme, and the shared parts  (2027-01-01) · Status: accepted
- One theme. The four old themes, the own colour of a person and of the organization are no longer used by the web. The columns in the database stay, unused.
- The mockup has 14 menu words; the system has more pages. Words of the mockup come first, in its order, with "Approvals" after "Home". The other pages stand behind "More" and "Master settings" at the end of the row. 15.9 builds the real settings page.
- "Damage" is a word of its own and opens the tab of the page "Returns and recovered".
- Font package `@fontsource-variable/noto-sans-bengali` (OFL, named in the mockup README) replaces three font packages. `dayjs` was already inside Ant Design and is now named in `package.json`, because the date field uses it for Bangla digits.
- The code is one field drawn as six boxes instead of Ant Design's six fields: those caught the Tab key, and one field can be filled by the phone.
- A unit in English is its short code (25 NOS), as BR writes it; in Bangla its name (২৫টি, ৩ সেট). Feet and inches name themselves. A unit added later without a name on the screens shows its code.
- The colours of the office levels in the organogram come from the theme. The server still holds the old ones, with green in them; the web no longer reads them.
- A stock category is a coloured mark with its name in ink. As text, the light blue and the yellow could not be read well.
- On the map the stores of the West are blue and those of the East amber, the same as in the charts (`docs/KPI.md`).
