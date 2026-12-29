# Requirements: BR P-Way MMS (Permanent Way Material Management System)

Client: Bangladesh Railway, Infrastructure Department · Prepared by Shibly Ahmed · Last updated: 2026-12-29
Sources: draft ToR (Oct 2025, not submitted), West Zone proposal (Apr 2026), DG presentation, organogram v7, pilot reports from Kamalapur (Nov 2024 – Jan 2025), the original B.R.E/1730 Excel, sample challans, the Daily Note (gangs), and requirement sessions with Shibly (16–17 Dec 2026).
How the system works, with every rule and default, is in `docs/WORKFLOW.md`. It wins when this file says something else. Never guess client facts: open questions are in `TODO.md`.

## 1. Background and goal
Each P-Way store office (**SSAE/WAY**) keeps track materials (rails, sleepers, fish plates, ERCs, fittings, oil, flags…) in paper registers. Every month it sends a return on form **B.R.E/1730**. Gangmen and waymen ask for items by phone. The store keeper hands them over and writes it down later ("direct stock out"). Nobody above the store can see stock in real time. Items cannot be found in a neighbouring store when one runs out, and monthly returns are late and hard to check.

The system digitises store work in **49 SSAE/WAY offices** (45 existing and 4 proposed; admin can add more) across the East and West zones. It gives every monitoring office, from AEN/SAEN up to the DG, a live view of exactly the stores it supervises. The system is built once for the whole railway. The 26 stores of the **West zone** start first, then the 23 of the East zone.

This repo is its own project, built for a real pilot (see `docs/WORKFLOW.md` and `docs/STRUCTURE.md`).

## 2. Demo story (drives `seed_br_demo` and the demo script in MANUALS.md)
1. **Admin** opens the organogram and shows HQ → CE East/West → DEN → AEN/SAEN → 49 SSAE/WAY. Admin adds a new office, *SSAE/WAY Test (TST)*, under AEN/SAEN Cumilla. The roles `SSAE-TST` and `SK-TST` are created automatically. Admin creates a user, assigns the user to `SK-TST`, and the user gets a message with the page of the first login.
2. Admin opens **Master settings**. Admin sets the issue limit at Cumilla for Elastic Rail Clip 90 lb A to 500 per issue, and chooses OTP by **email** (SMS is mocked).
3. **Store Keeper SK-CML** logs in (password + emailed OTP). The dashboard shows 4 pending tasks, the reorder list and a monthly-return reminder.
4. SK-CML does a **direct stock out** for Mate Abdul Karim of Gang 74: 800 ERCs and 350 GFN liners for "replace unserviceable, Up & Down line, km 298/1–301/9", with recovered material expected.
5. **SSAE-CML** (In-Charge) gets the code with receiver and items and tells it to the keeper. The GFN line is issued. The ERC line (over the limit) goes to **AEN/SAEN Cumilla**, who approves it. The challan prints in Bangla.
6. Two days later, SK-CML records the **recovered** 285 U/S ERCs against that issue. They go into S A Return stock as U/S.
7. **Mate Abdul Karim** opens the mobile app and requests 20 fish plates and 80 fish bolts. Only 12 fish plates are in stock. SSAE-CML approves 12 and sends a **store-to-store request**. AEN-CML uses "Where is it in stock?", sees Laksam has 184, and orders a transfer. Laksam dispatches with challan, gate pass and carrier. Cumilla receives it and the mate is notified.
8. SSAE-CML raises a **purchase requisition**. It goes to AEN/SAEN Cumilla, then to DEN-1 Chattogram. When it is approved it shows "awaiting supply". Later a stock in against that requisition closes it.
9. On the 1st, the system drafts the **B.R.E/1730** return for November. SK checks it and SSAE submits it. The month locks and the PDF and Excel go to AEN-CML, SAEN-CML, DEN1-CTG, CE-E and ADG-INFRA.
10. **DEN-1 Chattogram** and **HQ** dashboards show value, below-reorder, trends, most-used items, dead stock and return status. Each sees only its own scope. AEN-CML tries to open a Feni document by URL and gets "not found".
11. On the **rail map**, HQ clicks the Laksam–Cumilla track. It shows the gauge, km, maximum speed and the responsible SSAE/WAY, AEN and DEN with names and phone numbers. Clicking an office opens its stock summary.
12. Everything switches between Bangla and English live. The mobile app works on a phone.

## 3. Scope
| Built (phases 11 to 13, and what is kept of the first build) | Mocked until keys or a server exist | Planned, with the phase |
|---|---|---|
| Offices, organogram, roles per office, staff, gangs, acting persons, stores going live one by one | SMS: a mock outbox; the CloudXino adapter waits for its key | Memo numbers, challan and gate pass as BR prints them, B.R.E/1730, messages (14) |
| Login by mobile number, password and code | E-mail: a local mail catcher, or Gmail with `EMAIL_MODE=gmail` | New look, public home page, all screens rebuilt (15) |
| Items with clean-up, opening stock, limits per post and item, master settings | | Rail map with real track (16) |
| Stock in and out, requisitions, returns, recovered material, damage, category move, count, transfers, purchase requisitions | | Pages for DG, ADG and CE (17) |
| Monthly return, 27 reports, dashboards, rail map and phone pages of the first build | | Flutter app for Android with push messages (18), real data and server (19) |

Not planned: barcode label printers, a link to another personnel system, e-GP, forecasts with AI.

## 4. User roles
Roles are created **per office** with the name `{POST}-{OFFICE_CODE}`. Each role has a **type**: *Monitoring* or *SSAE/WAY (end user)*. It also has a **dashboard type** and an **office scope**. By default the scope is the office subtree, and new offices under it are included automatically. The admin can add or remove offices.

| Post | Office level | Type | Dashboard | Key permissions |
|---|---|---|---|---|
| System Admin (`ADMIN`) | IT cell | — | Admin | offices, users, roles, items, master settings, notification matrix |
| DG, ADG-INFRA | HQ | Monitoring | HQ | view all; reports |
| CE (`CE-E`, `CE-W`), ACE | Zone | Monitoring | HQ (zone) | view zone; order transfers between divisions and out of the zone; decide a purchase above BDT 20 lakh or without a rate |
| DEN (`DEN1-CTG`…) | Division | Monitoring | DEN | approve purchase requisitions, order transfers between sub-divisions, re-open a month, answer papers that waited 3 days for the AEN/SAEN |
| AEN, SAEN (`AEN-CML`, `SAEN-CML`), one office | Sub-division | Monitoring | AEN/SAEN | approve every stock in, what is above a limit, damage, category move and count; order transfers; first step of a purchase requisition. One of the two is enough. |
| SSAE (`SSAE-CML`), Store In-Charge | SSAE/WAY | End user | In-Charge | everything in the store; approves requisitions; gets the code for every stock out; starts purchase requisitions; submits the monthly return |
| SK (`SK-CML`), Store Keeper / Computer Operator | SSAE/WAY | End user | Store Keeper | enters papers as the SSAE instructs, prepares items, prints challans, counts; hands out with the code of the SSAE |
| Requester (Mate / Keyman / Wayman) | Gang under an SSAE/WAY | End user (mobile) | Mobile home | create requisitions, track, return; sees only own requests |

## 5. Modules
| Module | Purpose | Spec |
|---|---|---|
| br_org | Office levels, offices, organogram, office roles and scope, mini HRM, sections and gangs | `modules/br_org.md` |
| br_comms | Email/SMS adapters, OTP service and login gate, notification matrix, delivery log | `modules/br_comms.md` |
| br_items | BR item attributes, pools and grades, sanction scale, reorder, item clean-up, opening stock | `modules/br_items.md` |
| br_store | Store settings (enforcement, limits), direct out/in, requisition issue, return, recovered, damage, pool transfer, audit | `modules/br_store.md` |
| br_transfer | Store-to-store request, availability finder, order, dispatch, receive, inspection | `modules/br_transfer.md` |
| br_purchase | Purchase requisition and supply tracking | `modules/br_purchase.md` |
| br_reports | Challan, gate pass, B.R.E/1730, monthly return workflow, report catalogue, schedules | `modules/br_reports.md` |
| br_dash | Scope-aware KPIs and the 8 dashboards | `modules/br_dash.md` |
| br_map | Stations, lines, track segments, jurisdictions, places, base map, map UI | `modules/br_map.md` |
| br_mobile | Mobile PWA for requesters, SSAE and officers | `modules/br_mobile.md` |

## 6. Main workflows
The rules are in `docs/WORKFLOW.md`, who approves what is in `docs/modules/approvals.md`. In short:
- **Stock in:** keeper → SSAE → AEN/SAEN → stock. It counts on the day it was received.
- **Direct stock out:** keeper or SSAE enters → lines above the limit go to the AEN/SAEN, the others go on → code of the SSAE → stock drops, challan number, message to the receiver.
- **Requisition:** mate, keyman or office → SSAE approves, approves less, sends back or refuses → above the limit also the AEN/SAEN → items ready → code of the SSAE → challan.
- **Store-to-store transfer:** the SSAE asks → the officer over both stores orders (AEN/SAEN, DEN or CE), several items on one order → code of the sending SSAE → on the way → counted on arrival; what is short or damaged goes to the AEN/SAEN.
- **Purchase requisition:** SSAE → AEN/SAEN → DEN → CE above BDT 20 lakh or without a rate → waits for supply → closes when all is received.
- **Unused items returned:** requester or keeper → SSAE → back in the same category. **Recovered material:** as stock in, into S A Return.
- **Damage, category move, count with differences:** AEN/SAEN. **Opening stock:** SSAE, then AEN/SAEN, then it is locked.
- **Monthly return:** draft on the 1st → keeper checks → SSAE submits → month locked → PDF and Excel to AEN/SAEN, DEN, CE and HQ. Only the DEN opens a month again.

## 7. Integrations
| System | Purpose | Demo | Later | Notes |
|---|---|---|---|---|
| Email | OTP, notifications, monthly returns | Mailpit; Gmail SMTP with `EMAIL_MODE=gmail` | BR mail server | Gmail sending limits apply |
| SMS | OTP, alerts | Mock outbox page | CloudXino (chosen). Three other gateways are empty shells and go in 14.5 (CO-209) | BTRC: local licensed A2P routes; Bangla content |
| Push messages | Alerts on the phone | none | Firebase (14.5, 18.2) | needs an account, see `TODO.md` |
| Login | Authentication | our own: mobile number, password and code (`docs/modules/login.md`) | BR SSO if any | |
| OpenStreetMap | Rail lines and stations | Approximate demo file (`docs/data/stations-demo.json`) | HDX/Geofabrik OSM export import | ODbL attribution |
| Protomaps PMTiles | Offline base map | Bangladesh extract | — | Self-hosted, no API key |

## 8. Reports and dashboards
- **Dashboards (8):** HQ (DG/ADG/CE), DEN, AEN/SAEN monitoring, SSAE In-Charge, Store Keeper, Admin, plus *pending tasks* and *out-of-stock / reorder* widgets on every dashboard. KPIs: stock value, item lines, below reorder, out of stock, pending approvals, transfers in transit, returns submitted, monthly receipts vs issues trend, value by pool, most-used items, dead stock (no movement in 12 months), return status by DEN. Monitoring users can narrow the offices shown.
- **BR forms:** challan, gate pass, B.R.E/1730 monthly return.
- **Reports (ToR A–T plus pilot):** monthly inventory stock, consumption (all/detail), direct stock in, direct stock out, stock out by employee, my issued items, item issue by item, item issue by employee, requisition by employee, requisition list, stock ledger, ledger summary, ledger detail, purchase report, stock register, current stock, stock overview, opening stock, physical stock entry, stock adjustment, entitlement, transfer, return & recovered, damage write-off, reorder & out-of-stock, dead stock. All reports export to PDF, Excel and Word and are scope-filtered.

## 9. Non-functional
- Bangla first, English available; Bangla digits; Asia/Dhaka; BDT with lakh/crore display.
- Users are not very tech-savvy: big buttons, numbered steps, tap choices, inline warnings, A-/A/A+ text size.
- Security: login by mobile number, password and code; five wrong tries lock it for 15 minutes; RBAC with office scope on every query; immutable audit log; login history; a code for a stock out allows 5 tries, and three unused ones in a row lock code entry.
- Scale target: 49+ offices, ~600–1,000 items, ~300 office users + ~2,000 requesters, one VM.
- Deployment: developer desktop (Docker) → demo VM behind Nginx. NDC/Meghna cloud later.

## 10. Open questions
Answered in December 2026: organogram v7 is used (store Chakaria, SAEN Dhaka); item codes are `PW-{GROUP}-{####}`; unit rates come from BR with the opening stock.

Everything still open is in `TODO.md`: "Decisions needed from Shibly" and "Waiting for Bangladesh Railway".
