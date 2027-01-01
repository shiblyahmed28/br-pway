# Changelog: BR P-Way MMS

Newest first. Each closed phase is a git tag (`phase-NN-done`). Add entries under **Unreleased**. The changes of the first build (phases 0 to 10) ended with the tag `v1.0-demo`.

## Unreleased

### 15.1 Theme, shell and shared parts
- New look from `docs/mockup/theme.html`: blue bar with emblem, system name and office, yellow line, one row of menu words. The side menu, the green and the old themes are gone. One font for everything: Noto Sans Bengali, bundled.
- Text size, language, help and sign-out are in the menu behind the name. Pages the mockup has no word for are behind "More" and "Master settings".
- Shared parts for all coming screens, shown on `/dev/ui` in debug mode only.
- Date fields show Bangla digits and months on a Bangla screen, also in an English browser, and can be typed with digits of either kind (CO-221).
- A quantity is written with its unit in the language of the screen: "২৫টি", "25 NOS" (CO-256). Messages by bell, SMS, push and e-mail do the same (CO-262).
- The organogram has no green any more; the layer list and the legend of the map no longer cover each other.
- "Page not found", "not allowed" and "something went wrong" are plain messages without a drawing.
- Fixed: the six boxes for a code caught the Tab key, so the keyboard could not leave them (BUG-237).

### 14.99 Audit of phase 14
- Fixed: the message "items handed out" of a requisition names the challan number and the items (BUG-232).
- Fixed: numbers of papers stand in Bangla digits in Bangla messages (BUG-233).
- Fixed: the English memo register names the cause of a cancelled number in English (BUG-234).
- Changed: dialogs and menus open without animation in a browser that asks for less motion; the browser tests use that (BUG-235).
- Fixed: the rail map goes to a place that was searched before the map had loaded (BUG-236).

### 14.5 SMS, push, bell and e-mail
- Codes go by SMS, everything else by push and bell. Only people without the app get other messages by SMS; the monthly return goes by e-mail. The defaults follow the table in `docs/WORKFLOW.md`.
- Push messages through Firebase, with a mock while there is no key. A push names no person, item or quantity. Phones without the app any more are forgotten, and the SMS goes instead.
- New messages: items handed out (to the requester), and a transfer ordered or sent (to the officer who ordered it).
- A limit for SMS per day, with a warning to the Admin at 80%. Codes always go.
- The Admin page shows whether SMS and push are real, a mock or without a key. `make sms-check` and `make push-check` send one real message.
- Removed: the SMS gateways BulkSMSBD, MiM SMS and SendMySMS, which were only shells (CO-209).
- After the update: `migrate` (`docs/DEPLOY.md`, "E-mail and SMS").

### 14.4 Monthly return: check, submit, lock, re-open
- Every submit keeps its PDF and Excel as they were sent. After a re-opening both versions stay, with the reason, and can be downloaded from the page.
- Papers of the month that still wait are listed with a link. They no longer stop the check or the submit; afterwards they count as a late entry.
- The setting "Who receives the monthly return" works now (CO-234).
- The daily job makes up drafts of months that were missed while the server stood still, tries again after a failure, and never reminds twice.
- Fixed: a return that waits for the DEN's answer no longer looks as if it was not sent (BUG-229).
- After the update: `migrate`. The worker makes the files of returns submitted earlier, 20 an hour.

### 14.3 B.R.E/1730 as BR prints it
- The monthly return follows the form: emblem, period and store, five stock categories in one PDF, each with its own page and serial numbers, quantities in columns of their own, one line for each paper of an item, late entries under remarks, signatures on the last page (CO-202). The Excel has the same columns, one sheet per category.
- The sanction scale is printed by condition: new 65, S/H 60, U/S 50, unless the Admin set another one for the item or store (CO-233). Nothing warns about it any more; the setting is gone (CO-257).
- The category tabs of the page now show the paper of that category; before, they did nothing.
- `make return-check` proves that every return adds up with the ledger and with the next month.
- Fixed: in the PDF viewer of Chrome the letters of "ট্রেন", "ট্রলি" and the like lay on top of each other, on every paper (BUG-227).
- Fixed: the category tabs of the monthly return follow the language of the page (BUG-228).
- Fixed: the first clicks after a start were slow, because each server process compiled the Python libraries again. The image now holds them compiled (BUG-226).
- Removed: the address `/br/reports/bre1730/`, which no screen used (CO-261).
- After the update: a host Nginx needs `proxy_read_timeout 130s;` (`docs/DEPLOY.md`).

### 14.2 Challan, gate pass and the check of a paper
- The challan and gate pass follow the form in the mockup: receiver, representative and supplier sign, the remarks are one joined cell, long papers repeat the heading.
- The gate pass carries the number of its challan, unless the store has a separate number for gate passes.
- The first print by the store is the original; every later print says "অনুলিপি" with the time. A reversed paper prints "বাতিল".
- The QR code holds a random key. Its public page, in Bangla and English, shows only whether the paper is genuine, its number, date, store, number of lines and state. The setting "Print the QR code" now works (CO-236).
- Units are printed in Bangla on every BR paper; "টা (nos)" became "টি" (CO-255).
- The monthly return names who checked and who sent it in the language of the page, and in Bangla on the paper (CO-260).
- Fixed: the challan for office use names its receiver (BUG-225).
- After the update: `migrate`. Codes on papers printed earlier still open.

### 14.1 Memo numbers
- The Admin sets the official memo number of each store: 18 or 22 digits, every part in its own field, a preview in Bangla digits, a start date and a reason (CO-226). A kind of paper can have a number of its own.
- Challans, gate passes, transfer orders and monthly returns carry the memo number and an issue number that starts at 1 every 1 January. Older papers keep their number.
- New page "Memo register": every number with its paper, date, receiver and state, also as Excel. A reversed stock out, a cancelled order and a re-opened month leave their number there as cancelled.
- A store without a memo number cannot go live (CO-245).
- After the update: `migrate`. Then set the memo number of every live store at once: without it no stock out, transfer order or monthly return is written. The demo gets its numbers from `make seed-br`.

### 13.99 Audit of phase 13
- The login page takes no code while the last one belongs to an earlier try; it says to wait and ask for a new one (BUG-215).
- A page that was still open during an update loads itself again instead of ending in an error (BUG-216).
- Unused items that came back before 13.7 become free stock when a physical count finds them and it is approved (CO-253).
- The AEN/SAEN, DEN or CE writes the transfer request of a store that is not live yet; before, nobody could (CO-254). A live store still asks for itself.
- An Excel import of opening stock no longer goes around the approvals of a store (BUG-218).
- "Items ready" also takes stock that came in after the approval; before, the keeper had to wait for a job (BUG-222).
- Quantities typed in Bangla digits count on the arrival of a transfer, the physical count and stock in; before, a short arrival could not be entered that way (BUG-221).
- The approvals name the sender in Bangla on the Bangla page, and the physical count, the filled-in quantities and the step numbers show Bangla digits (BUG-219, BUG-220).
- The number beside Approvals follows the language (BUG-217), and the carrier box of a transfer no longer touches the button beside it.
- Documents: REQUIREMENTS, TOR-COMPLIANCE, GAPS, STRUCTURE, KNOWN-LIMITS, API and six module documents say what is built now. `TODO.md` lists the decisions Shibly has to take and the questions for BR, each with the step that needs the answer, and seven new gaps (CO-255 to CO-261).
- For developers: `make check` runs the frontend tests before the backend tests instead of beside them, and the import speed is measured alone (BUG-224, D-BR-137). The new route `transfer-stores` is in the permission tables (BUG-223).
- Result of the audit: PASS (`docs/audits/phase-13-audit.md`).

### 13.8 Purchase requisition with CE step
- The SSAE starts it. The page offers every item below its reorder level with stock, level, monthly use, what is asked already and a suggested quantity, which can be changed.
- A missing rate is shown as "দর নেই" and sends the requisition to the CE after the DEN, like a value above the set amount.
- Each requisition shows its steps with date, person and days. The list shows where it is and for how long.
- Fixed: the form to change a draft opened once per item.
- After the update: `migrate`. The keeper can no longer start a purchase requisition.

### 13.7 Returns, old material, damage, category move, count
- Unused items are stock again only when the SSAE agrees, or the AEN/SAEN when the SSAE wrote it (CO-249). They go back to the category and condition they left from and no longer count in the monthly limit.
- A return asked on the phone is the same paper. The person sees the answer there, corrects or takes it back.
- Old material: for each issue the page shows given, expected, unused, S/H, U/S and what is open. The SSAE closes the rest with a reason.
- A damage report and a category move take several items in one paper. A damage report takes photos, which the approver sees.
- A count can write down stock that is held for a requisition or a stock out. The hold ends and the sheet names the papers. Rails are printed in feet and inches (CO-216).
- After the update: `migrate`. Return requests from the phone that nobody had answered go back to their writer.

### 13.6 Store-to-store transfer with several items
- One request, order, challan and gate pass can carry several items (CO-201). Older orders became orders with one item.
- The officer over both stores orders: AEN/SAEN, DEN, CE, or between East and West the CE of the zone that sends. A request can be sent on to the next officer. All their names are on the challan.
- The transfer leaves with the code of the sending SSAE; the approval step before it is gone (CO-250). "Not my instruction" works here too.
- The receiving store counts each item: good, damaged, short. The good part is stock at once; the rest waits for the AEN/SAEN of the receiving store. Before, the giving store's officer answered.
- A transfer to a store that is not live yet is closed with the signed challan.
- An order and a stock out can no longer promise the same last piece (CO-215).
- After the update: `migrate`.
- Seen in the walk and fixed: several items can be asked for in one form, the officer reads what is short or damaged under its own label, numbers in Bangla on the transfer pages, and the boxes of the arrival no longer move while somebody types.

### 13.5 Stock in, real date and late entry
- A receipt or a direct stock out counts on the day it happened, in the monthly return, the reports, the monthly limit and the dashboards (BUG-204, CO-251). The day of entry is kept beside it.
- When the return of that month is submitted, it counts in the current month with the remark "late entry, 29 November 2026", in Bangla on the return.
- An entry more than three days late needs a reason, which the SSAE and the AEN/SAEN read before they approve. The number of days is a master setting (CO-231).
- A late stock out that an earlier day could not bear is refused, and the message names the day.
- Every stock in except recovered material needs at least one paper (CO-214). The rate is needed only for what was bought.
- The approval of the AEN/SAEN for stock in can be switched off per store and kind (CO-231).
- After the update: `migrate`. Old entries keep the day they were entered.

### 13.4 Requisition from request to stock out
- The keeper puts the items ready and the requester is told. The stock leaves with the code of the SSAE, exactly as a direct stock out, and the challan is printed at once. Before, the stock went down first and the requester got a code.
- Lines within the limit no longer wait for a line above it: they go on under a number of their own.
- The switch "approval of the SSAE" for requisitions works per store (BUG-202, CO-232). Off: a request within the limit goes straight to the store.
- "Not my instruction" also for a requisition: the items go back, the keeper is told.
- One status line on the web page and the phone: each step with date, person and reason.
- The stock shown at a requisition leaves unserviceable items out (CO-246). Who may not see figures reads a word.
- The approver on the phone sees the limit, and cuts a line to it with one press.
- After the update: `migrate`.

### 13.3 Direct stock out
- The code of a stock out goes to the SSAE of the store, or to who acts for them, with the receiver, the number of items and the main item. It replaces the approval of the SSAE (CO-228, CO-248).
- The setting `br.approval.direct_out` works: the AEN/SAEN is asked never, above the limit, or always. Lines within the limit leave the store while the others wait.
- "Not my instruction": the SSAE cancels an issue they did not order, and the writer is told.
- When the stock changed before the code was typed, nothing is issued and the message names the item.
- The receiver gets a message with challan number and items; without a login as SMS. The AEN and SAEN get a list of all stock out of the day before every morning.
- New field: the day the material left the store. The code box has "Later", which keeps the paper.
- The older stock, transfer and requisition addresses no longer change the stock of a BR store (BUG-203).
- Gone: the switch "In-Charge approval" of a direct stock out.
- After the update: `migrate`, and restart `beat` and `worker`.

### 13.2 Limits per post and person
- A limit is now for a post (mate, keyman, wayman, other) or one person, for an item or a category, for one store or every store; per issue and per month. The first one found counts, and without one the SSAE decides alone.
- Requisitions follow the limits too (BUG-201), and both ways out of the store use up one monthly figure. Approved and not yet collected counts, unused items that came back do not.
- Above the limit a requisition goes to the AEN/SAEN after the SSAE. The SSAE sees the limit at each line and can cut the quantity to it with one press.
- The DEN decides too for a large excess when that is switched on (CO-230). New setting: how many times the limit is "large" (3).
- Two papers at the same moment cannot both take the last free quantity.
- Store settings > Limits is new: every store or one store, person or post, copy, and Excel out and in with a check before saving. The phone and the direct stock out show the limit, what was drawn and what is left.
- Gone: limits in taka and the tiers of the first build.
- After the update: `migrate` (it says how many limits moved).

### 13.1 One approval rule book
- Who approves what is decided in one place, `br_store/rulebook.py`, with a table in `docs/modules/approvals.md` that a test compares with the code. All BR papers use it.
- Nobody can answer a paper they wrote, changed or sent, also not as acting person or as DEN. What the SSAE writes goes to the AEN/SAEN instead of being approved at once (CO-203).
- Every stock in and every category move waits for the AEN/SAEN. A damage report goes to the AEN/SAEN directly.
- A paper that waits reminds after one day, and after three days the DEN may answer too and is told. Both are settings (CO-229).
- The sender hears every answer. A damage report, a category move and a count that were sent back can be corrected and sent again (CO-240). The message about a refused stock out now gives the reason.
- New: reversal. The store asks on the paper itself, the AEN/SAEN answers, the opposite entry is posted and both stay visible. New tab "Reversal" under Returns.
- After the update: `migrate` and `br_sync_roles`.

### 12.99 Audit of phase 12
- Fixed BUG-214: a paper that an absent In-Charge writes waits for the person who acts for them.
- New tests for the ways in that must stay shut: a token of the old login server, a code of another number, a person who is switched off; and a locked number does not lock the office. A real receipt, issue and reversal in a store that is not live are refused and change nothing.

### 12.3 Store names, acting persons and stores going live
- A store is shown as `SSAE/WAY-রাজবাড়ী` everywhere: screens, papers, messages, exports. The Admin types only the place; the form of the name is a setting that works now (CO-235).
- New page "Acting persons": the Admin or the officer one level up names who acts for an SSAE, AEN, SAEN or DEN, from one day to another. Codes, approvals and messages go to that person, the absent one cannot approve, and the challan shows both names.
- One function answers who holds a post now; approvals, messages, transfers, returns and papers use it. In a store without a keeper the SSAE has the keeper's rights.
- Store states: proposed, in preparation, live, closed. Only a live store moves stock. The office card lists what is missing and the Admin turns the store live. The dashboard marks a store that has not started.
- `br_sync_roles` now registers rights that came with an update and completes the System Admin role; before, both were missed on an install that already ran.
- After the update: `br_sync_roles` (`docs/DEPLOY.md`, "Updating an install made before 12.3").

### 12.2 Our login is the only one
- The website logs in with mobile number, password and code: pages for login, first login and forgotten password, in Bangla and English. After the login the page that was asked for opens; an ended session says so.
- Keycloak is removed: container, realm, themes, settings, adapters, its event reader and the old set-password pages. Its database on an install that runs stays, unused. How to update: `docs/DEPLOY.md`, "Updating an install made before 12.2".
- Everybody does the first login once. No old password was copied.
- The system starts in 28 seconds instead of 67 (images built, same computer).
- Mobile numbers are stored as `01XXXXXXXXX` and accepted with +88 and in Bangla digits. A login needs a number, and nobody can get the number somebody else logs in with (CO-243). New command `list_login_numbers`.
- Requests the page makes on its own no longer keep a session open (CO-242).
- The demo people have the password in `docs/MANUALS.md`; it is refused outside demo mode.
- `create_super_admin` makes the person only; `set_login_password` gives the number and the password.
- The message about a new account says how to do the first login. The message "password reset requested" of the base is gone, nothing sent it any more.
- Removed: `/br/otp/end-session/`, `/br/auth/set-password/…`, `/users/{id}/reset-password/`, the switch for the code at login, `BR_OTP_GATE`, `KEYCLOAK_*`, `KC_*`.

### 12.1 Login by mobile number, password and code: backend
- New app `br_login` with the API `/api/v1/auth/`: website login (number and password, then a code), first login, forgotten password, phone app login, change password, log out, list and end own devices. The web app moves to it in 12.2.
- Five wrong passwords or codes lock a number for 15 minutes (CO-212). No answer shows whether a number exists.
- The settings `br.login.phone_days`, `web_otp` and `browser_days` are read now; new: `codes_per_number` and `tries_per_address` (CO-213, CO-227). 50 people of one office can log in within ten minutes.
- `br.otp.channel` is `sms` by default; without an SMS provider codes still go by e-mail (D-BR-124).
- New message `br.login.password_changed`, command `set_login_password`, and `OTP_FIXED_CODE` for a demo on the own computer.

### 11.99 Audit of phase 11
- Fixed BUG-209: DEN roles of an install that already ran lose the right to change settings (migration `br_org.0008`), so the menu no longer shows a page that refuses them.
- Fixed BUG-210: a direct stock out or a receipt that was sent back is listed with its reason, opens in the form with "Correct and send again" and goes out as the same paper. The keeper gets a message (`br.direct_out.sent_back`, `br.stock_in.sent_back`, `br.stock_in.rejected`). Receipts not sent yet can be cancelled from the list.
- Fixed BUG-212: a transfer, purchase requisition or count sheet the person may not see says "Not found" on the page.
- Fixed BUG-213: steps of a paper that happened in the same moment are listed in their real order.
- An approved stock in tells the keeper, with the receipt number (`br.stock_in.approved`), as the page always promised.
- Fixed BUG-211: the dashboard names a removed store value in Bangla, and the messages about a stock out waiting for approval no longer have a gap for a challan number that does not exist yet.

### 11.3 Master settings
- Every row of the table "Master settings" in `docs/WORKFLOW.md` is a registered setting with one sentence in Bangla and English. A test compares the API with the table.
- `setting(key, office, at)` reads every rule: the store's own value, the general value, the default. The answers of single stores moved into the settings; nothing was lost.
- Each change needs a reason and is kept with old value, new value, person and time. Both settings pages ask for it.
- Only the Admin changes settings, limits and chains. A DEN no longer can.
- A paper in progress keeps the rules it started with.
- New API: `GET /br/settings/`, `GET` and `PUT /br/settings/{key}/`. `PUT /settings/{key}/` now needs a `reason`.
- Removed: the switches for approving your own paper, stock below zero and a month without lock, and a theme setting that nothing read.
- A test fails when a setting has no test that turns it both ways. Settings built later are CO-226 to CO-239.
- Fixed BUG-208 (the store settings page kept loading for a person the server refuses).

### 11.2 Own name, unused parts removed
- The old product name is gone from compose, image names, settings, e-mails, the web app, Keycloak texts and documents. New installs use the database `br_pway` and the realm `br-pway`; a running install keeps the names in its `.env`.
- One page table (`frontend/src/routes/pageRoutes.tsx`) holds every page with its permission. The edition switch and `BrOutlet` are gone.
- Removed: the pages of the old base that no menu opened, the header search, labels, scanning, base dashboards, base reports, snapshots and custody, with their API, jobs, permissions and settings. Their tables stay.
- Messages link to BR pages; links in messages already sent are redirected.
- Fixed BUG-206 (a link to an unknown requisition kept loading) and BUG-207 (a role with a removed permission could not be saved).
- Backup and restore read the database name from the running database, and older backup files can still be restored.

### 11.1 Rules, tracking and quality gates
- `make ci` (gate 1) and `make e2e` (gate 2) are the two checks every step must pass. `make status`, `make status-check` and `make due PHASE=X.Y` keep the plan honest.
- The browser tests run on a stack of their own in memory, in the official Playwright image. The demo on the machine is not touched, and `.env` is not read.
- `seed_br_demo --profile e2e`: Rajbari, Kushtia and Kashiani with their officers, 30 items and two months of history.
- The backend tests copy one migrated database instead of migrating once per worker; the tests that compare the code with `docs/` no longer skip in Docker.
- Fixed BUG-205: seven settings were missing from the list of settings or from the module documents.
- The documents, prompts, decisions and browser tests of the first build moved to the archive.
