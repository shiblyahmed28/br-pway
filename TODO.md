# TODO: BR P-Way MMS

The single list of all work. `STATUS.md` is made from this file, so keep the formats exactly.
Phases 0 to 10 were the first build. Their list is in `docs/archive/v1/` after step 11.1.
Marks: `[ ]` not started, `[~]` in progress, `[x]` done, with results, for example `(ci ok e2e ok manual ok model:sonnet a1b2c3d)`.

## Plan

### Phase 11: Own project, clean rules and gates
- [ ] 11.1 Rules, tracking and quality gates {opus}
- [ ] 11.2 Remove the Smart Inventory name, link and unused parts {sonnet}
- [ ] 11.3 Master settings: every rule in one place, proven by tests {opus}
- [ ] 11.99 Phase audit {opus}

### Phase 12: Login by mobile number, people and offices
- [ ] 12.1 Login by mobile number and OTP: backend {opus}
- [ ] 12.2 Remove Keycloak and connect the web app {opus}
- [ ] 12.3 Store names, acting persons and stores going live {opus}
- [ ] 12.99 Phase audit {opus}

### Phase 13: Store workflows as decided
- [ ] 13.1 One approval rule book {opus}
- [ ] 13.2 Limits per post and item, per issue and per month {opus}
- [ ] 13.3 Direct stock out {opus}
- [ ] 13.4 Requisition from request to stock out {opus}
- [ ] 13.5 Stock in, real date and late entry {opus}
- [ ] 13.6 Store-to-store transfer with several items {opus}
- [ ] 13.7 Returns, recovery, damage, category move, count, opening stock {opus}
- [ ] 13.8 Purchase requisition with CE step {sonnet}
- [ ] 13.99 Phase audit {opus}

### Phase 14: Official papers and messages
- [ ] 14.1 Memo number management {opus}
- [ ] 14.2 Challan, gate pass and genuineness check {sonnet}
- [ ] 14.3 B.R.E/1730 as BR prints it {opus}
- [ ] 14.4 Draft, check, submit, lock, re-open {sonnet}
- [ ] 14.5 SMS, push, bell and e-mail {sonnet}
- [ ] 14.99 Phase audit {opus}

### Phase 15: New web screens
- [ ] 15.1 Theme, shell and shared parts {opus}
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
| CO-201 | gap | review | 13.6 | A transfer order holds one item only | an order with three items prints one challan with three lines | open |
| CO-202 | gap | review | 14.3 | The B.R.E/1730 print does not match BR's form | page image next to the mockup, differences listed and accepted | open |
| CO-203 | gap | review | 13.1 | The Store In-Charge's own entries skip approval | table test shows AEN/SAEN is always asked | open |
| CO-204 | gap | first build | 15.4 | Forms start with the category Imprest even when the item cannot be held there | the category follows the chosen item | open |
| CO-205 | gap | first build | 15.9 | "Something went wrong" was seen once on the office page right after sign-in | cause fixed, or a test shows it cannot happen | open |
| CO-206 | manual-test | first build | 19.3 | The production files were never started | a clean machine reaches the login page | open |
| CO-207 | gap | review | 11.1 | 18 old markers in the code have no row here, so the status check fails | each one is solved, reworded or has its own row, and the status check passes without weakening the script | open |
| CO-208 | gap | first build | 11.1 | The timing test `test_500_units_are_issued_in_under_three_seconds` fails when the machine is busy (3.05 to 3.7 s against a limit of 3 s) | the test passes reliably in `make ci` without being skipped or weakened | open |

## Bugs
| ID | Title | Steps / expected / actual | Target | Status |
|----|-------|---------------------------|--------|--------|
| BUG-201 | Requisitions ignore issue limits | ask for more than the limit / AEN/SAEN decides / it passes | 13.2 | open |
| BUG-202 | In-Charge approval switch does nothing for requisitions | switch it off / goes straight to the store / still waits | 13.4 | open |
| BUG-203 | Issue without BR challan through the older stock API | keeper posts a stock document / refused / stock drops | 13.3 | open |
| BUG-204 | Late receipt lands in the wrong month | received 29 November, entered 2 December / November / December | 13.5 | open |
| BUG-205 | Five settings are missing from the module docs | run test_index_matches_the_module_docs / passes / fails | 11.1 | open |

## Blocked (waiting for a decision)
- none

## Waiting for Bangladesh Railway (work goes on with the value in docs/WORKFLOW.md, "Open points for BR")
- Memo number format and each store's number; meaning of the sanction scale; name of store DA; real limits; map speeds and store areas; item list; permission to use the emblem; who registers the Android app

## Decisions to review (taken by the builder)
- none

## Change requests
| ID | Title | Requested by / date | Status | Doc |
|----|-------|---------------------|--------|-----|

## Backlog (only items Shibly approved to leave out)
- none
