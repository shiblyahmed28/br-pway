# TODO: BR P-Way MMS

The single list of all work. `STATUS.md` is made from this file, so keep the formats exactly.
Phases 0 to 10 were the first build. Their documents are kept, see `docs/STRUCTURE.md`.
Marks: `[ ]` not started, `[~]` in progress, `[x]` done, with results, for example `(ci ok e2e ok manual ok model:sonnet a1b2c3d)`.

## Plan

### Phase 11: Own project, clean rules and gates
- [x] 11.1 Rules, tracking and quality gates {opus} (ci ok e2e ok manual ok model:opus 2fd0793)
- [x] 11.2 Remove the old product name, link and unused parts {sonnet} (ci ok e2e ok manual ok model:opus 0d44d57)
- [x] 11.3 Master settings: every rule in one place, proven by tests {opus} (ci ok e2e ok manual ok model:opus 6bed4f4)
- [x] 11.99 Phase audit {opus} (ci ok e2e ok manual ok model:opus 7545d79)

### Phase 12: Login by mobile number, people and offices
- [x] 12.1 Login by mobile number, password and OTP: backend {opus} (ci ok e2e ok manual ok model:opus 50d84e9)
- [x] 12.2 Remove Keycloak and connect the web app {opus} (ci ok e2e ok manual ok model:opus 333f6e3)
- [x] 12.3 Store names, acting persons and stores going live {opus} (ci ok e2e ok manual ok model:opus 64172bf)
- [x] 12.99 Phase audit {opus} (ci ok e2e ok manual ok model:opus 7476941)

### Phase 13: Store workflows as decided
- [x] 13.1 One approval rule book {opus} (ci ok e2e ok manual ok model:opus 53aef9d)
- [x] 13.2 Limits per post and item, per issue and per month {opus} (ci ok e2e ok manual ok model:opus c63ad44)
- [x] 13.3 Direct stock out {opus} (ci ok e2e ok manual ok model:opus c0a1fc9)
- [x] 13.4 Requisition from request to stock out {opus} (ci ok e2e ok manual ok model:opus 06c1915)
- [x] 13.5 Stock in, real date and late entry {opus} (ci ok e2e ok manual ok model:opus abcb47e)
- [x] 13.6 Store-to-store transfer with several items {opus} (ci ok e2e ok manual ok model:opus c821ee6)
- [x] 13.7 Returns, recovery, damage, category move, count, opening stock {opus} (ci ok e2e ok manual ok model:opus ac9aab5)
- [x] 13.8 Purchase requisition with CE step {sonnet} (ci ok e2e ok manual ok model:opus 0ae6271)
- [x] 13.99 Phase audit {opus} (ci ok e2e ok manual ok model:opus f6c1415)

### Phase 14: Official papers and messages
- [x] 14.1 Memo number management {opus} (ci ok e2e ok manual ok model:opus 292b983)
- [x] 14.2 Challan, gate pass and genuineness check {sonnet} (ci ok e2e ok manual ok model:opus a253e0e)
- [x] 14.3 B.R.E/1730 as BR prints it {opus} (ci ok e2e ok manual ok model:opus efad1b7)
- [x] 14.4 Draft, check, submit, lock, re-open {sonnet} (ci ok e2e ok manual ok model:opus 7b13522)
- [x] 14.5 SMS, push, bell and e-mail {sonnet} (ci ok e2e ok manual ok model:opus 26d5af5)
- [x] 14.99 Phase audit {opus} (ci ok e2e ok manual ok model:opus d6bbc69)

### Phase 15: New web screens
- [x] 15.1 Theme, shell and shared parts {opus} (ci ok e2e ok manual ok model:opus 6fc3c31)
- [ ] 15.2 Public home page and login {sonnet}
- [ ] 15.3 Home of SSAE and Store Keeper {opus}
- [ ] 15.4 Stock out and requisition screens {sonnet}
- [ ] 15.5 Stock in and transfer screens {sonnet}
- [ ] 15.6 Stock, returns, damage, count, purchase {sonnet}
- [ ] 15.7 Monthly return and reports {sonnet}
- [ ] 15.8 Home of AEN/SAEN and DEN, approvals {sonnet}
- [ ] 15.9 Admin: settings, limits, memo numbers, people, offices, items {sonnet}
- [ ] 15.10 Remove the old web app parts {sonnet}
- [ ] 15.99 Phase audit {opus}

### Phase 16: Rail map
- [ ] 16.1 Real track, stations and sections {opus}
- [ ] 16.2 Interactive map screen {opus}
- [ ] 16.3 Station pages and corrections by the Admin {sonnet}
- [ ] 16.99 Phase audit {opus}

### Phase 17: Dashboards for DG, ADG and CE
- [ ] 17.1 KPI data per store and month {opus}
- [ ] 17.2 API for the management pages {opus}
- [ ] 17.3 DG, ADG and CE pages {sonnet}
- [ ] 17.4 Monthly summary by e-mail {sonnet}
- [ ] 17.99 Phase audit {opus}

### Phase 18: Flutter app
- [ ] 18.1 Flutter project, gates and theme {opus}
- [ ] 18.2 Login, PIN and push {opus}
- [ ] 18.3 Work without internet and safe sending {opus}
- [ ] 18.4 Screens for mate, keyman and wayman {sonnet}
- [ ] 18.5 Screens for Store Keeper and SSAE {sonnet}
- [ ] 18.6 Screens for AEN/SAEN and DEN {sonnet}
- [ ] 18.7 DG, ADG, CE pages and the map {sonnet}
- [ ] 18.8 APK, versions and end of the mobile web pages {opus}
- [ ] 18.99 Phase audit {opus}

### Phase 19: Ready for the pilot
- [ ] 19.1 Demo data for the new flows {sonnet}
- [ ] 19.2 Whole workflow and every setting {opus}
- [ ] 19.3 Production server, backup and watch {sonnet}
- [ ] 19.4 User guides in Bangla {sonnet}
- [ ] 19.5 Real offices, people and items {sonnet}
- [ ] 19.99 Phase audit {opus}

## Carry-over register
Every gap goes here the moment it is found, with a target step from the plan. In code: `# TODO(CO-001): ...`. Write a pipe inside a cell as `\|`.
| ID | Type | Found in | Target | What is missing | Done when | Status |
|----|------|----------|--------|-----------------|-----------|--------|
| CO-201 | gap | review | 13.6 | A transfer order holds one item only | an order with three items prints one challan with three lines | done |
| CO-202 | gap | review | 14.3 | The B.R.E/1730 print does not match BR's form | page image next to the mockup, differences listed and accepted | done |
| CO-203 | gap | review | 13.1 | The Store In-Charge's own entries skip approval | table test shows AEN/SAEN is always asked | done |
| CO-204 | gap | first build | 15.4 | Forms start with the category Imprest even when the item cannot be held there | the category follows the chosen item | open |
| CO-205 | gap | first build | 15.9 | "Something went wrong" was seen once on the office page right after sign-in | cause fixed, or a test shows it cannot happen | open |
| CO-206 | manual-test | first build | 19.3 | The production files were never started | a clean machine reaches the login page | open |
| CO-207 | gap | review | 11.1 | 18 old markers in the code have no row here, so the status check fails | each one is solved, reworded or has its own row, and the status check passes without weakening the script | done |
| CO-208 | gap | first build | 11.1 | The timing test `test_500_units_are_issued_in_under_three_seconds` fails when the machine is busy (3.05 to 3.7 s against a limit of 3 s) | the test passes reliably in `make ci` without being skipped or weakened | done |
| CO-209 | stub | first build | 14.5 | Three SMS gateways (BulkSMSBD, MiM SMS, SendMySMS) are only shells; CloudXino is the real one | each shell is built against the vendor's API or removed, and the settings list only gateways that work | done |
| CO-210 | gap | first build | 11.3 | A setting can be stored per store and per item, but no API sets such a value | `setting(key, office)` reads store values and the API writes them; the unused item column has a use or a reason | done |
| CO-211 | gap | first build | 11.2 | The BR pages are served by the shell because the router of the old base has no place for them | the BR routes stand in the router and `BrOutlet` is gone or only draws the page | done |
| CO-212 | gap | first build | 12.1 | Wrong sign-in codes are counted per code only; docs/WORKFLOW.md locks the login for 15 minutes after five | a test shows the lock, its end after 15 minutes, and that a new code does not reset the count | done |
| CO-213 | gap | first build | 12.1 | At most 20 codes per network address in ten minutes: a big office behind one address is held up now that every login needs a code | the limit protects against misuse without stopping 50 people of one office in a test | done |
| CO-214 | gap | first build | 13.5 | Papers are asked for only with a purchase requisition or a project; docs/WORKFLOW.md asks for one with every stock in except recovered material | a test for each kind of stock in | done |
| CO-215 | gap | first build | 13.6 | Ordering a transfer does not take the lock that an issue takes at the same store, so both may promise the same stock | a test orders and issues the last piece at the same moment and only one succeeds | done |
| CO-216 | gap | first build | 13.7 | A count cannot write down stock that is held for a requisition, and rails are printed as decimals on the count sheet | a shortage bigger than the free stock can be approved and frees the hold; the sheet prints feet and inches | done |
| CO-217 | gap | first build | 15.8 | The approval list has no box for a comment or a smaller quantity, though a reason is always needed to send back or reject | send back and reject ask for the reason in the list for every kind of paper | open |
| CO-218 | gap | first build | 15.8 | An approver cannot open some papers they approve, for example a count sheet | every row of the approval list opens its paper, read only | open |
| CO-219 | gap | first build | 15.6 | The stock list is put together in memory and leaves out items that were never received | a query for all 49 stores answers within 2 seconds on full demo data, and out of stock includes items with a reorder level and no receipt | open |
| CO-220 | gap | first build | 15.7 | Reports filter by store, category, condition, text and dates only; the mockup also draws other filters | the filters equal those of the mockup | open |
| CO-221 | gap | first build | 15.1 | Date fields follow the language of the browser, not of the screen | a date field shows Bangla digits and months in Bangla on an English browser | done |
| CO-222 | gap | first build | 16.1 | Junction marks come from the demo file only, `km_start` of a line is never applied, and a track lists all gangs of the store | real data marks the junctions, kilometres start where the line says, and a track shows the gangs of its own kilometres | open |
| CO-223 | gap | first build | 17.1 | Goods sent back from the road are counted as a receipt in the daily figures | a test with a returned transfer leaves the receipts of both stores unchanged | open |
| CO-224 | manual-test | first build | 19.3 | No real SMS was ever sent through CloudXino (Shibly gives the key and the word) | `sms_check` passes and one real SMS arrives | open |
| CO-225 | manual-test | 11.2 | 11.99 | The "Page not found" screen of a removed page was not seen in Chrome: the browser tool refused to show `/inventory/stock` | the screen is seen in Chrome in both languages, or Shibly has looked at it | done |
| CO-226 | gap | 11.3 | 14.1 | Memo numbers: the row of the settings table points to the number series only | the memo number format and the number of each store are set on the settings page and a test prints both | done |
| CO-227 | gap | 11.3 | 12.1 | The settings for the phone login (days, website code, known browser) are stored but nothing reads them, and codes go by e-mail, not SMS | the login reads `br.login.*`; `br.otp.channel` gets the default of docs/WORKFLOW.md; each has a two-way test and leaves `WAITING` | done |
| CO-228 | gap | 11.3 | 13.3 | `br.approval.direct_out` is stored but not read; the stock-out code goes to the issuer by default and the choice `incharge` acts like `issuer` | both follow docs/WORKFLOW.md, with two-way tests | done |
| CO-229 | gap | 11.3 | 13.1 | `br.approval.reminder_days` and `br.approval.den_after_days` are stored but not read | a waiting paper reminds after the first and tells the DEN after the second, with two-way tests | done |
| CO-230 | gap | 11.3 | 13.2 | `br.approval.den_large_excess` is stored but not read, and limits per post and per person are not there | the DEN signs above the large excess when it is on (two-way test); the limits per post and person exist | done |
| CO-231 | gap | 11.3 | 13.5 | `br.approval.in_*`, `br.approval.direct_in` and `br.entry.late_reason_days` are stored but not read | each kind of stock in follows its switch and a late paper needs a reason, with two-way tests | done |
| CO-232 | gap | 11.3 | 13.4 | `br.enforce.incharge_req_issue` is stored but requisitions do not read it (see BUG-202) | a two-way test at one store | done |
| CO-233 | gap | 11.3 | 14.3 | `br.sanction.new`, `.sh` and `.us` are stored but not read | the return prints the scale by condition, with two-way tests | done |
| CO-234 | gap | 11.3 | 14.4 | `br.return.recipients` is stored but not read | a level taken out gets no return, with a two-way test | done |
| CO-235 | gap | 11.3 | 12.3 | `br.store.name_format` is stored but not read | every place shows the name by the setting, with a two-way test | done |
| CO-236 | gap | 11.3 | 14.2 | `br.challan.qr` is stored but not read | a challan prints with and without the QR code in a test | done |
| CO-237 | gap | 11.3 | 18.8 | `br.app.oldest_version` is stored but not read | an older app is told to update, with a two-way test | open |
| CO-238 | gap | 11.3 | 17.4 | `br.summary.enabled` and `br.summary.day` are stored but not read | the monthly summary follows both, with two-way tests | open |
| CO-239 | gap | 11.3 | 17.1 | Critical items and KPI targets are rows of the settings table without a place to set them | the Admin sets both through the API and the figures follow, with tests | open |
| CO-240 | gap | 11.99 | 13.1 | The sender is not told every answer: an approved damage report or category move sends no message, and sending back a damage report, a move or a count closes it like a rejection | for every kind of paper a test shows that approve, send back and reject each reach the sender, and that a paper sent back can be corrected | done |
| CO-241 | gap | 11.99 | 15.8 | The page beside the approval list shows the sender's English name on the Bangla screen | the name follows the language there and in the list | open |
| CO-242 | gap | 12.1 | 12.2 | Requests the web page makes on its own (new messages) would keep a session open for ever | the web app sends `X-Background` with them, and a browser test or screen test shows it | done |
| CO-243 | gap | 12.1 | 12.2 | A login number of a person without a staff record (`LoginAccount.mobile`) can later be given to a staff record of somebody else, who then wins | the staff form refuses a number that another person signs in with, with a test | done |
| CO-244 | gap | 12.2 | 15.2 | A signed-in person cannot change the password on the website or see and end the own logged-in browsers and phones; the server can do both (`/auth/password/change/`, `/auth/devices/`) | the user menu opens a page for both, in Bangla and English, with a Playwright test | open |
| CO-245 | gap | 12.3 | 14.1 | A store can go live without a memo number, because memo numbers do not exist yet | the memo number is registered as a check with `golive.register_check`, and a test shows a store without one is refused | done |
| CO-246 | gap | 12.99 | 13.4 | The stock figure an approver sees on a requisition adds up every condition: 883 new and 7 unserviceable read as 890 | the figure is shown by condition and category, or leaves unserviceable stock out, with a test | done |
| CO-247 | gap | 12.99 | 15.8 | Doubled or wrong office words for a Chief Engineer: the header says "Chief Engineer Chief Engineer East", and the dashboard says "Central HQ" though only the own zone is shown | both name the zone once, in both languages, with a screen test | open |
| CO-248 | gap | 13.1 | 13.3 | The SSAE still approves a keeper's direct stock out before the code; docs/WORKFLOW.md replaces that step by the code of the SSAE. The same for the release of a transfer (13.6) | the code goes to the SSAE, the step is gone from the rule book for a stock out, and CO-250 has the transfer | done |
| CO-249 | gap | 13.1 | 13.7 | An unused return does not ask the rule book yet: the store takes it in alone | the return waits for the SSAE, or the AEN/SAEN when the SSAE wrote it, with tests of approve, send back and reject | done |
| CO-250 | gap | 13.1 | 13.6 | The SSAE still approves the release of a transfer that a keeper writes, before the code | the code goes to the SSAE and the step is gone from the rule book, with a test | done |
| CO-251 | gap | 13.3 | 13.5 | A direct stock out keeps the day the material left the store, but stock, limits and reports still use the day it was entered, and a late one asks for no reason | the real date counts for the ledger, the monthly limit and the reports, and a late entry needs a reason, with tests | done |
| CO-252 | gap | 13.5 | 15.5 | The stock in form starts every item in the Imprest category, also an item that may only be held in another one; the server then refuses it | the form offers only the categories of the chosen item and starts with the right one, with a test | open |
| CO-253 | gap | 13.7 | 13.99 | Unused items that came back before 13.7 lie in the state "returned"; no page of BR brings them back to free stock | such stock can be found and brought back to free stock (or written off) with an approval, or it is shown that no store has any, with a test | done |
| CO-254 | gap | 13.99 | 13.99 | Nobody can ask for items for a store that is not live and has no users yet, so a transfer to it (docs/WORKFLOW.md, "Sending to a store that is not live yet") can never start from the screens | the officer who orders for that store can write the request in its name, a live store still asks for itself, with tests, and TC-TRANSFER-17 is walked in Chrome | done |
| CO-255 | gap | 13.99 | 14.2 | The wording of a transfer order, which is printed on the challan, names the unit in English ("৫০ NOS"). The Bangla name of that unit itself holds English letters: "টা (nos)" | order wording and every BR paper print the unit in Bangla only, with a test | done |
| CO-256 | gap | 13.99 | 15.1 | The screens show the code of the unit (NOS, SET, FT) in Bangla too | one shared part shows the unit in the language of the screen, with a screen test in both languages | done |
| CO-257 | gap | 13.99 | 14.3 | The stock list warns when stock is above the sanction scale (`br.stock.over_sanction_warn` is on as delivered). docs/WORKFLOW.md: the scale is printed only, no warning until BR confirms what it means | no page or message warns about the scale, the setting is gone or off, with a test | done |
| CO-258 | gap | 13.99 | 19.3 | After an update the roles get new rights only when somebody runs `br_sync_roles` by hand. When it is forgotten people silently miss rights: on the demo here the CE could not order transfers from 13.6 on | the update command does it itself, or the health check reports missing rights, with a test | open |
| CO-259 | gap | 13.99 | 19.3 | `.env.example` has three lines that nothing reads: `SENTRY_DSN`, `OLLAMA_URL`, `AI_MODEL`. Errors on the server are therefore reported to nobody | the unused lines are gone, and the watch of 19.3 also reports errors of the application | open |
| CO-260 | gap | 13.99 | 14.2 | The monthly return names who checked and who sent it by the account name, which is in English | the page and the paper show the Bangla name in Bangla, as the approvals do (`selectors_status.names`), with a test | done |
| CO-261 | gap | 13.99 | 14.3 | `GET /br/reports/bre1730/` has no screen: the monthly return page uses its own address | the address is used by a screen or gone, and `docs/API.md` says so | done |
| CO-262 | gap | 14.99 | 15.1 | Messages in Bangla show the code of the unit too ("ফিস প্লেট ২৫ NOS") | bell, SMS, push and e-mail in Bangla name the unit in Bangla, as the papers do since CO-255, with a test | done |
| CO-263 | gap | 15.1 | 15.9 | The line above the title of the Admin pages still names the old menu ("Administration / Organogram", "Daily work / Gangs") | the line is gone or names the word of the new menu, in Bangla and English | open |
| CO-264 | gap | 15.1 | 15.10 | The server still keeps colours that the web no longer reads: `band_color`, `node_color` of an office level (with green), theme and colours of a person | fields, columns and their tests are removed with a new migration, or the reason to keep them is in DECISIONS | open |

## Bugs
| ID | Title | Steps / expected / actual | Target | Status |
|----|-------|---------------------------|--------|--------|
| BUG-201 | Requisitions ignore issue limits | ask for more than the limit / AEN/SAEN decides / it passes | 13.2 | done |
| BUG-202 | In-Charge approval switch does nothing for requisitions | switch it off / goes straight to the store / still waits | 13.4 | done |
| BUG-203 | Issue without BR challan through the older stock API | keeper posts a stock document / refused / stock drops | 13.3 | done |
| BUG-204 | Late receipt lands in the wrong month | received 29 November, entered 2 December / November / December | 13.5 | done |
| BUG-205 | Five settings are missing from the module docs | run test_index_matches_the_module_docs / passes / fails (the docs had them, the list in the code did not; two others were the other way round) | 11.1 | done |
| BUG-206 | A link to a requisition that does not exist keeps loading | open `/requisitions/<unknown id>` / "Not found" / loading lines that never end | 11.2 | done |
| BUG-207 | A role that holds a permission the code no longer has cannot be saved | open such a role, change its name, save / saved / refused as an unknown permission | 11.2 | done |
| BUG-208 | Store settings keep loading for a person the server refuses | open `/br/settings/store` when the answer is 403 / a message with "Try again" / loading lines that never end | 11.3 | done |
| BUG-209 | On an install that already ran, a DEN still sees "Store settings" and only gets an error there | sign in as a DEN after the update / no such menu entry / the entry opens an error | 11.99 | done |
| BUG-210 | A stock out or receipt that the In-Charge or AEN sent back cannot be corrected, nobody is told, and its stock stays held | send a stock out back with a reason / the keeper is told, corrects it and sends it again / it is on no page | 11.99 | done |
| BUG-211 | Two wording faults: "Value cleared" in English on the Bangla dashboard; a gap where a challan number should be in two messages | clear a store value; send a stock out for approval / Bangla words, no gap / English words, a double space | 11.99 | done |
| BUG-212 | A transfer, purchase requisition or count sheet of another office leaves an empty page | as the AEN open the address of a transfer of another sub-division / "Not found" on the page / an empty page and a short pop-up | 11.99 | done |
| BUG-213 | Steps of the same moment are listed in the wrong order | open a demo requisition / "written", then "sent for approval" / the other way round | 11.99 | done |
| BUG-214 | While somebody acts for them, an absent SSAE still counts as In-Charge for papers they write themselves | name an acting SSAE, let the absent one send an opening stock or stock out / it waits for the acting person / it skips the In-Charge step | 12.99 | done |
| BUG-215 | The code page says a code was sent a moment ago, but that code does not work for the new login | log in, go back before typing the code, log in again within a minute / the page says to wait and ask for a new code / it lets you type the earlier code, which counts as a wrong try | 13.99 | done |
| BUG-216 | After an update of the system a page that was still open ends in an error when the user goes on | keep a page open, install a new version, open another menu item / the page loads itself again with the new version / an error page until the user reloads | 13.99 | done |
| BUG-217 | The number beside Approvals in the menu is in English digits on the Bangla screen | sign in as an AEN with a paper waiting, in Bangla / Bangla digits / "1" | 13.99 | done |
| BUG-218 | An Excel file with opening stock goes around the approvals | as the super admin upload opening stock for a BR store on `/admin/imports` and import it / refused, like every older page / the stock is added without the SSAE or AEN/SAEN, because the job that posts it runs outside a route | 13.99 | done |
| BUG-219 | The sender of a waiting paper is named in English on the Bangla approvals page and phone | in Bangla open a requisition of the mate under Approvals / "আব্দুল করিম" / "Abdul Karim" | 13.99 | done |
| BUG-220 | English digits on the Bangla page of the physical count | in Bangla open a count, send one without a reason, open one that was sent / Bangla digits in the number, the message and the counted figure / "PV-2026-000002", "1টি", "10" | 13.99 | done |
| BUG-222 | Stock that came in after the approval cannot be put ready | approve 12, count the store down to 5, take 100 in, press "Items ready" / 12 ready / "There is no stock to issue", or only the part that was held, until the 15-minute job has run | 13.99 | done |
| BUG-223 | The new route `transfer-stores` was missing from the two permission tables of the tests | run `backend/tests/authz` / every route has its row / three tests fail (the route itself was closed to people without the right) | 13.99 | done |
| BUG-225 | The challan of a stock out for office use prints no receiver | as the SSAE stock out for "Office use", open the challan / "প্রাপক" says office use, as the memo register does / the line is empty (older than 14.1) | 14.2 | done |
| BUG-224 | The gates failed on a busy machine without a fault in the product | run `make ci` and `make e2e` beside other work / same result as alone / the frontend tests ran beside pytest and out of time, the import speed was measured beside eight workers, the browser tests clicked a list that was closing | 13.99 | done |
| BUG-221 | Quantities typed in Bangla digits are not counted with on three pages | in Bangla receive a transfer and type ৪৫ of 50 / 5 short and a box for the reason / no shortage, no reason, the server refuses; the count shows no difference and stock in no value | 13.99 | done |
| BUG-226 | Two browser tests of the Admin time out when other projects load the machine | run `make e2e` while other stacks run their browser tests / 66 pass / "User created" and "Mock (demo)" came just after the 5 seconds a check waits (office tree 3.1 s instead of 0.2 s); the next full run passed 66 of 66; it failed again in 14.3: the image held no compiled libraries, so each server process compiled them during its first requests (fixed; a real delay, but not proven to be the cause of the failed test). Then found with traces: the test's click on the role was lost while the list was drawn again, and its Enter for the search opened a second empty form when the closing panel gave the focus back. Both corrected in `br-admin.spec.ts`: 22 of 22 repeats pass, 4 of 6 before | 14.99 | done |
| BUG-227 | Letters with "ট্র" overlap in the PDF viewer of Chrome | open any BR paper with "ট্রেন" or "ট্রলি" in Chrome, e.g. the Relief Train stock of the monthly return / the word is readable, as in other viewers / "ন" stood on top of "ট্র", on every PDF since the first build | 14.3 | done |
| BUG-228 | The category tabs of the monthly return have Bangla names on the English page | open the monthly return in English / "Relief Train Stock (4 rows)" / "রিলিফ ট্রেন স্টক (4 rows)" | 14.3 | done |
| BUG-229 | A return whose re-opening is asked says "19 days left" and "It will be mailed to" | as the SSAE submit a return, ask to re-open it / "Submitted" and "Mailed to": it is sent and stays locked until the DEN answers / the page treated it as not sent | 14.4 | done |
| BUG-230 | "Send again" sends an SMS to a person who has the app | open a skipped SMS ("has the app") in the delivery log, press Send again / no SMS: only people without the app get one / it was sent | 14.5 | done |
| BUG-231 | A login test fails on a slow machine | `make ci` beside other work / the answers for a known and an unknown number are the same / the test compared a running countdown, 59 and 58 seconds; the product was right | 14.5 | done |
| BUG-232 | The message for an issued requisition does not name the challan number and the items | hand out a requisition, read the bell of the requester / the challan number and the items, as for a direct stock out (docs/WORKFLOW.md) / only the number of the requisition | 14.99 | done |
| BUG-233 | Numbers of papers stand in English digits in Bangla messages | read the bell in Bangla after a stock out / "চালান ৫৪.০১…", numbers follow the language / "চালান 54.01…" | 14.99 | done |
| BUG-234 | The English memo register gives the cause of a cancelled number in Bangla | reverse a stock out, open the register in English / "Reversed: …" / "রিভার্স: …" | 14.99 | done |
| BUG-235 | A browser test clicks beside the button of a dialog that is still opening | `make e2e` while other projects load the machine / the transfer request is sent / the button was 24 by 9 pixels at the click (trace of `br-demo.spec.ts` step 7); dialogs now open at once for a browser that asks for less motion, and the browser tests ask for it | 14.99 | done |
| BUG-236 | The rail map does not go to a place that is searched while the map still loads | open the rail map on a slow machine, search Kushtia at once / the map goes there / the details open, the map stays on the whole country (found by the browser test of demo step 11) | 14.99 | done |
| BUG-237 | The keyboard cannot leave the six boxes for a code | on the login page, at the code, press Tab / the next button has the focus / the focus jumps back to the first empty box (found by the keyboard test of 15.1) | 15.1 | done |
| BUG-238 | The organogram is still green | open the organogram / no green, as docs/mockup says / green bands and boxes, the colours came from the server (found in the walk of 15.1) | 15.1 | done |
| BUG-239 | On the rail map the legend covers the end of the layer list | open the map as Admin on a screen 760 px high / both can be read / "Show hidden stations" lies under the legend (found in the walk of 15.1) | 15.1 | done |

## Blocked (waiting for a decision)
- none. Work can go on with phase 14. The questions below have a date by which the answer is needed.

## Decisions needed from Shibly
Answer in any form, for example "1a, 3b". The first choice is the recommended one. "Until then" is what happens without an answer.

| No. | Question | Choices | Needed before | Until then |
|---|---|---|---|---|
| 1 | Who asks for items for a store that is not live and has no users yet? (CO-254) | a) The officer who orders for that store writes the request; the SSAE of the sending store still confirms with the code. b) The SSAE of the sending store writes it, the officer orders. c) Nobody, only live stores can receive | 13.99 (now) | a) is built |
| 2 | Is the system already running on the VM, and when does it get the update? With phase 12 everybody must open "First login" once and choose a password | a) Update after phase 14, when the papers look right. b) Update after phase 13. c) Wait for 19.3 | the next update | You update it yourself; nobody touches the VM |
| 3 | Real SMS: the CloudXino key, the sender name, and your word to send one real SMS (CO-224) | a) Key before 14.5. b) Stay with e-mail until the pilot | 14.5 | Codes go by e-mail |
| 4 | A daily limit for SMS, so the costs cannot run away. Codes are always sent | a) You name a number. b) The builder starts with 500 a day and you change it on the settings page | 14.5 | b) |
| 5 | Who owns the Firebase account for messages to the phone? | a) An account of Bangladesh Railway. b) Yours, moved to BR later | 14.5, at the latest 18.2 | Messages stay in the bell |
| 6 | Which e-mail address sends the monthly returns? Gmail allows only a limited number a day | a) A mail server of BR. b) Gmail for the pilot | 14.4 | The local mail catcher, nothing leaves the computer |
| 7 | Text for the public home page: notices, forms and guides, help contacts | a) You send them. b) The Admin fills them in later | 15.2 | The page says that nothing has been published yet |
| 8 | Pictures on the home page: three pictures from Wikimedia, with the credit line their licence asks for | a) Use them until BR sends its own. b) Wait for pictures of BR | 15.2 | a) |
| 9 | Who registers as the Android developer, and who keeps the signing key? Without the key no update of the app can ever be installed | a) BR registers, the key is kept in two places. b) You register for BR | 18.8 | Test versions only |
| 10 | Server for the pilot: where, which address (domain), who looks after it | a) Server or data centre of BR. b) A rented server in Bangladesh. c) The present VM | 19.3 | Tried on a clean test machine only |
| 11 | How much work may be lost at most, and where is the second copy of the backup? | a) One day, a copy every night on a second machine. b) One hour, which needs a second database server | 19.3 | a) without the second machine |
| 12 | The old login accounts lie unused in a database of their own (D-BR-125). Delete them? | a) Yes, after a backup, when phase 12 has run on the VM for a month. b) Keep them | any time | They stay |
| 13 | The text of the ToR is not in this project, so the list of what it asks for could not be checked word by word | a) Put the file into `docs/data/`. b) Leave the list by subject as it is | 19.99 | b) |

**Please look at these seven first** in the long list "Decisions to review". They change who approves, or the stock figures:
1. A damage report goes straight to the AEN/SAEN. The SSAE is not asked before (13.1).
2. Every stock in waits for the AEN/SAEN, also one the SSAE wrote (13.1).
3. Items damaged on the way are written off after the yes of the AEN/SAEN. They do not go into the U/S stock (13.6).
4. Items sent to a store that is not live leave the books. That store counts them in its opening stock (13.6).
5. Three failed codes in a row lock the SSAE's codes until the Admin opens them, also when the keeper typed them (13.3).
6. When a late paper falls between two submitted months, it goes into the current month (13.5).
7. A rate of 0 counts as a missing rate, so the CE is asked for that purchase too (13.8).

## Waiting for Bangladesh Railway
Work goes on with the value in the third column.

| Question for BR | Needed before | Used until then |
|---|---|---|
| Memo number: 18 or 22 digits, and the number of each store | 14.1 to print real ones; a store goes live only with it | Both formats can be entered, demo numbers |
| Meaning of the sanction scale 65 / 60 / 50 | 14.3 | Printed only |
| A real, filled B.R.E/1730 to compare with | 14.3 | The sample Excel |
| A form for the gate pass | 14.2 | The layout of the challan |
| Wording of a transfer order on the challan | 14.2 | A built-in Bangla sentence |
| Permission to use the emblem | 15.2 | Used as asked |
| `298/1`: is the 1 a post or a hundred metres? | 16.1 | 298.100 |
| Speeds, platforms, borders and positions of the stores on the map | 16.1 | Map data where it exists, blank otherwise |
| Targets of the KPIs in `docs/KPI.md` | 17.1 | The proposed targets, changeable by the Admin |
| Name of store DA: Dhaka or Kamalapur | 19.5 | `SSAE/WAY-Kamalapur` |
| Real limits per post and item | 19.5 | No limit, the SSAE decides |
| The cleaned list of items (526 rows, 335 items) and the unit rates | 19.5 | The list as cleaned; rates come with the opening stock |
| People with post and mobile number, gangs with km, reorder levels | 19.5 | Demo people |

## Decisions to review (taken by the builder)
- 11.1 (D-BR-113): the small demo for the browser tests also gives a little stock to a fourth store, Jashore. The three named stores are under one AEN/SAEN, so without a neighbour no browser test could show that a person does not see other stores.
- 11.1 (D-BR-112): the browser tests run in memory and open no port on the computer.
- 11.1 (D-BR-114): tests copy one prepared database, already with its permission table, instead of building it again. `make ci` still builds it once from zero, and takes 21 minutes instead of 42.
- 11.2 (D-BR-116): new installs get the new names for the database and the sign-in service. The install on this computer and the one on the VM keep the names in their `.env`, so nothing has to be moved. Do not copy the new names into an old `.env`.
- 11.2 (D-BR-117): the search box in the header was removed. It opened only pages of the old product, and the mockup has no such box. Labels, scanning, the old dashboards and reports and the custody register are removed too; their empty tables stay.
- 11.2 (D-BR-118): old messages that point at a removed page open the new page instead.
- 11.3 (D-BR-119): every change of a rule now asks for a reason, also on the page "Master settings" of the base, and a change counts for new papers only.
- 11.3 (D-BR-120): the old table with the answers of single stores is copied into the settings and then left as it is, unused. Nothing is deleted.
- 11.3 (D-BR-121): three switches are gone, because docs/WORKFLOW.md says they can never change: approve your own paper, stock below zero, no lock after submit.
- 11.3 (D-BR-121): a DEN could change limits and settings of the own stores in the first build. Now only the Admin can, as docs/WORKFLOW.md says.
- 11.3 (D-BR-122): two values still differ from docs/WORKFLOW.md until their step: codes go by e-mail (12.1), and the stock-out code goes to the person who issues (13.3). With SMS as the default nobody could sign in, because there is no real SMS key yet.
- 12.1 (D-BR-124): codes go by SMS as decided. As long as no SMS provider is set up and nobody chose a channel, they still go by e-mail, or nobody could sign in.
- 12.1 (D-BR-123): wrong passwords and wrong codes are counted together: five in all lock the login for 15 minutes. A person who is already signed in is not thrown out by the lock.
- 12.1 (D-BR-123): the website logs out after 30 minutes without use, and after 10 hours in any case, as until now.
- 12.1: two new master settings: codes one number may ask for in 10 minutes (5), and logins from one network address in 10 minutes (200).
- 12.2 (D-BR-125): the old login accounts are not deleted. They stay in a database of their own that nothing reads. You can drop it by hand once you are sure.
- 12.2 (D-BR-125): everybody opens "First login" once and chooses a password. No old password was copied.
- 12.2 (D-BR-125): a person with a login must have a mobile number of their own. A gang member without a login may have none.
- 12.2 (D-BR-125): the demo password changed to `Demo@BR-12345`, because the Admin needs 12 characters.
- 12.2: the word Keycloak is still in the plan, the changelog, the decisions, the update guide and two restore scripts (so that a backup of before 12.2 can be restored). No code that runs uses it.
- 12.2 (D-BR-125): there is no switch any more that turns the login code off. The setting "code only in a new browser" stays.
- 12.3 (D-BR-126): when an existing system is updated, a store that already has stock papers is live, and every other store waits as "in preparation" until the Admin turns it live. The demo stores are live from the start.
- 12.3 (D-BR-126): a store in preparation can enter its opening stock and nothing else.
- 12.3 (D-BR-126): the DEN names who acts for an AEN, the AEN or SAEN who acts for an SSAE, the CE who acts for a DEN. The Admin can name anybody. A person who acts for the AEN may name like the AEN.
- 12.3 (D-BR-126): somebody who is away can still log in, read and write papers, but approvals of the post are refused until they are back, and their own papers wait for the acting person. Nobody can approve their own paper, also not while acting for the approver.
- 12.3 (D-BR-126): in a store without a keeper the SSAE also checks the monthly return before sending it.
- 13.1 (D-BR-127): every stock in and every category move now waits for the AEN or SAEN, also when the SSAE wrote it. Before, the SSAE's own paper was posted without anybody's yes.
- 13.1 (D-BR-127): a damage report goes straight to the AEN or SAEN; the SSAE is no longer asked first.
- 13.1 (D-BR-127): a waiting paper reminds again every day, not only once, and this holds for every kind of paper. The days are counted as 24 hours from the moment the paper reached that person.
- 13.1 (D-BR-127): who corrected a paper counts as its writer too and cannot approve it.
- 13.1 (D-BR-127): a damage report or a move that is sent back keeps its stock blocked until it is sent again or taken back.
- 13.1 (D-BR-128): opening stock and transfers cannot be reversed. A count corrects the first; a transfer belongs to two stores.
- 13.1 (D-BR-128): an issue on which items already came back is reversed only after those returns are reversed.
- 13.2 (D-BR-129): the old limits held for everybody at a store. Each one now stands four times, once per post, with the same quantity. You can then lower it for a keyman or wayman.
- 13.2 (D-BR-129): limits in taka and the steps "above ×3 the DEN" are gone, because docs/WORKFLOW.md has only quantities. The DEN can be switched on for a large excess. "Large" means more than 3 times the limit; the number is a setting.
- 13.2 (D-BR-129): unused items that come back are given back to the month in which they were issued, not to the month in which they return.
- 13.2 (D-BR-129): a request does not say from which category the items come. If the item may come from several, the smallest limit counts.
- 13.2 (D-BR-129): a request above the limit goes to the AEN or SAEN after the SSAE. If the SSAE cuts it down to the limit, nobody else is asked.
- 13.2 (D-BR-129): "Copy to other stores" copies the limits of posts; the limit of a named person stays where it is. An Excel file never removes a limit.
- 13.3 (D-BR-130): every store now needs an SSAE, or a person who acts for them, with a mobile number or e-mail. Without one nobody can issue there, and the message says so.
- 13.3 (D-BR-130): whoever may issue at the store may type the code. The right code counts, not who types it.
- 13.3 (D-BR-130): wrong codes count for the SSAE, because the code is theirs. After three failed codes in a row the SSAE's code entry is locked until the Admin opens it, also when the keeper typed them.
- 13.3 (D-BR-130): closing the code box with "Later" keeps the paper and its stock on hold. Only "Cancel this issue" gives it up.
- 13.3 (D-BR-130): "Not my instruction" cancels the whole paper, also the part that waits for the AEN or SAEN.
- 13.3 (D-BR-130): the message names the first line as the main item, and how many items there are.
- 13.3 (D-BR-130): the daily list goes to the AEN and SAEN at 07:30, for the day before, on the bell and by e-mail. It holds direct stock out and issues on requisitions, not transfers, because the AEN orders those.
- 13.3 (D-BR-130): the challan shows the SSAE who gave the code, with their stored signature.
- 13.3 (D-BR-130): the page now asks for the day the material left the store. Stock, limits and reports use that day from 13.5 on (CO-251).
- 13.4 (D-BR-131): when one line of a requisition is above the limit, the other lines go on under a new number. So one request can have two numbers; each page links to the other.
- 13.4 (D-BR-131): with the approval of the SSAE switched off, what the SSAE wrote still goes to the AEN/SAEN.
- 13.4 (D-BR-131): the mate no longer gets a code when collecting. The SSAE gets it, as with a direct stock out.
- 13.4 (D-BR-131): "Not my instruction" puts the items back but leaves the requisition approved.
- 13.4 (D-BR-131): unserviceable items are not counted as stock for a requisition and are never set aside for one.
- 13.5 (D-BR-132): a late paper of an open month also goes into the current month when a later month is already submitted. Otherwise the opening stock of the submitted return would change.
- 13.5 (D-BR-132): a requisition counts on the day the SSAE's code is typed. Only stock in and direct stock out ask for another day.
- 13.5 (D-BR-132): the unit rate is needed for purchases, contracts and direct stock in, and optional for projects, sections and recovered material.
- 13.5 (D-BR-132): with both approvals switched off for a kind of stock in, the keeper's receipt is stock at once.
- 13.5 (D-BR-132): papers posted before this update keep counting on the day they were entered.
- 13.6 (D-BR-133): when a store under the AEN/SAEN does not have the items, the officer sends the request on: to the DEN, then the CE, then the CE of the other zone. The other zone sees it only then.
- 13.6 (D-BR-133): damaged items that arrive are written off like missing ones once the AEN/SAEN agrees. They do not go into the U/S stock.
- 13.6 (D-BR-133): items sent to a store that is not live yet leave the books when the signed challan is attached. The new store counts them in its opening stock.
- 13.6 (D-BR-133): the code of the SSAE for a transfer has no off switch.
- 13.7 (D-BR-134): unused items go back to the category and condition they left from; nobody chooses a condition any more. If they came back damaged, report damage afterwards.
- 13.7 (D-BR-134): photos of damage are offered, not required. The expected quantity of old material is the issued quantity when the keeper wrote none.
- 13.7 (D-BR-134): when a count finds less than is free, the newest hold for a requisition or stock out ends first, and the sheet names it.
- 13.7 (D-BR-134): requests from the phone to return items that nobody had answered go back to the person who wrote them, with a note.
- 13.8 (D-BR-135): the suggested quantity counts what was used in the last 90 days, without transfers to other stores. Drafts are not counted as asked for.
- 13.8 (D-BR-135): a rate of 0 is treated as a missing rate, so the CE decides too. If the AEN or DEN cuts a large requisition below 20 lakh, the CE is still asked.
- 13.8 (D-BR-135): one reason is written for the whole purchase requisition; the mockup has one per item.
- 13.8 (D-BR-135): the keeper can no longer start a purchase requisition, only the SSAE.
- 13.6 (D-BR-133): when the AEN/SAEN has sent a request on to the DEN, they can still refuse it or order from a store of their own. The DEN is asked in addition, not instead.
- 13.99 (CO-253): unused items that came back before 13.7 become free stock through a physical count. The count finds them as surplus, the SSAE and AEN/SAEN approve, and they leave the old state. There is no separate page for it.
- 11.1: the decisions and the changelog of the first build were moved to the archive in full, and new files begin with phase 11.
- 13.99 (D-BR-136): the officer who orders for a store that is not live writes the request in its name, and may then order it as well. The SSAE of the sending store still confirms with the code. A live store always asks for itself.
- 13.99 (D-BR-136): importing opening stock from the old Excel import page is refused for the stores. The Opening stock page, which has its own Excel file, is the way.
- 14.1 (D-BR-138): the issue number starts again each January, so the same number comes back; number and year together are unique. Chosen by Shibly on 31 December 2026.
- 14.1 (D-BR-139): a transfer order takes its number from the sending store. A monthly return gets its number when it is submitted; when the DEN re-opens the month that number is cancelled and the next submit takes a new one.
- 14.1 (D-BR-139): a live store without a memo number writes no stock out, transfer order or monthly return until the Admin has set the number.
- 14.2 (D-BR-140): only the store's own keeper or SSAE takes the original of a challan. When somebody else opens it first, that print is a copy and the original is still there for the store.
- 14.2 (D-BR-140): the gate pass has the same number as its challan. It gets another one only when the Admin sets a separate number for gate passes.
- 14.2 (D-BR-140): the challan is signed by receiver, representative and supplier, as on the real one. The supplier is the SSAE; the name of the Store Keeper, the item code, the stock category and the emblem are no longer printed on it.
- 14.2 (D-BR-140): the unit "টা (nos)" is now "টি" everywhere.
- 14.3 (D-BR-141): the monthly return prints all five categories, also an empty one, and keeps the district and memo number, which the mockup does not show.
- 14.3 (D-BR-141): the scale 65, 60, 50 is printed as it is, not as a percentage. A scale set for an item or store wins.
- 14.4 (D-BR-142): papers that still wait no longer stop the keeper's check. They are shown with a link; after the submit they count in the month they are posted, as a late entry.
- 14.4 (D-BR-142): a level taken out of "Who receives the monthly return" gets nothing when a month is submitted. It still sees in the app that a return is missing, but does not get the draft by mail.
- 14.4 (D-BR-142): what was sent before an earlier re-opening, in the time before this step, was not stored and cannot be shown.
- 14.5 (D-BR-143): e-mails about approvals are switched off, because docs/WORKFLOW.md names e-mail only for the monthly return. People without the app get an SMS instead. The Admin can switch e-mail on again.
- 14.5 (D-BR-143): at most 1000 SMS parts a day, a warning at 80%. Above it only codes are sent. The Admin can change the number.
- 14.5 (D-BR-143): a person whose phone did not report in for 60 days gets SMS again.
- 14.5 (D-BR-143): the Store Keeper is no longer told of low stock, only the SSAE and AEN/SAEN, as the table in docs/WORKFLOW.md says.
- 15.1 (D-BR-144): one look for everybody. The old themes and the own colour of a person are gone.
- 15.1 (D-BR-144): the mockup has 14 words in the menu row, the system has more pages. "Approvals" stands after "Home"; the other pages are behind "More" and "Master settings" at the end of the row.
- 15.1 (D-BR-144): in Bangla a quantity is written "২৫টি", in English "25 NOS", on the screens and in messages.
- 14.99: the issue number starts at 1 again each January, but the file number before it stays until the Admin sets a new one. So the same full number can stand on a paper of 2026 and one of 2027. If BR changes the file number each year, the Admin has to enter the new one for 1 January.

## Change requests
| ID | Title | Requested by / date | Status | Doc |
|----|-------|---------------------|--------|-----|

## Backlog (only items Shibly approved to leave out)
- none
