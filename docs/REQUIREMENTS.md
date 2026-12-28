# Requirements: BR P-Way MMS (Permanent Way Material Management System)

Client: Bangladesh Railway, Infrastructure Department · Prepared by Shibly Ahmed · Last updated: 2026-12-17
Sources: draft ToR (Oct 2025, not submitted), West Zone proposal (Apr 2026), DG presentation, organogram v7, pilot reports from Kamalapur (Nov 2024 – Jan 2025), the original B.R.E/1730 Excel, sample challans, the Daily Note (gangs), and requirement sessions with Shibly (16–17 Dec 2026).
Anything not known is marked `TBD (ask)`. Never guess client facts.

## 1. Background and goal
Each P-Way store office (**SSAE/WAY**) keeps track materials (rails, sleepers, fish plates, ERCs, fittings, oil, flags…) in paper registers. Every month it sends a return on form **B.R.E/1730**. Gangmen and waymen ask for items by phone. The store keeper hands them over and writes it down later ("direct stock out"). Nobody above the store can see stock in real time. Items cannot be found in a neighbouring store when one runs out, and monthly returns are late and hard to check.

The system digitises store work in **49 SSAE/WAY offices** (45 existing and 4 proposed; admin can add more) across the East and West zones. It gives every monitoring office, from AEN/SAEN up to the DG, a live view of exactly the stores it supervises. The first rollout target is the **West Zone**. The system is built for the whole railway.

This repo is its own project, built for a real pilot (see `docs/WORKFLOW.md` and `docs/STRUCTURE.md`).

## 2. Demo story (drives `seed_br_demo` and the demo script in MANUALS.md)
1. **Admin** opens the organogram and shows HQ → CE East/West → DEN → AEN/SAEN → 49 SSAE/WAY. Admin adds a new office, *SSAE/WAY Test (TST)*, under AEN/SAEN Cumilla. The roles `SSAE-TST` and `SK-TST` are created automatically. Admin creates a user, assigns the user to `SK-TST`, and the user gets a message with the page of the first login.
2. Admin opens **Master settings**. Admin turns on *Store In-Charge approval* for direct stock out, sets the issue limit at Cumilla for Elastic Rail Clip 90 lb A to 500 per issue, and chooses OTP by **email** (SMS is mocked).
3. **Store Keeper SK-CML** logs in (password + emailed OTP). The dashboard shows 4 pending tasks, the reorder list and a monthly-return reminder.
4. SK-CML does a **direct stock out** for Mate Abdul Karim of Gang 74: 800 ERCs and 350 GFN liners for "replace unserviceable, Up & Down line, km 298/1–301/9", with recovered material expected.
5. **SSAE-CML** (In-Charge) approves on the phone (mobile PWA). The GFN line is issued after OTP. The ERC line (over the limit) goes to **AEN/SAEN Cumilla**, who approves it. The challan prints in Bangla.
6. Two days later, SK-CML records the **recovered** 285 U/S ERCs against that issue. They go into S A Return stock as U/S.
7. **Mate Abdul Karim** opens the mobile app and requests 20 fish plates and 80 fish bolts. Only 12 fish plates are in stock. SSAE-CML approves 12 and sends a **store-to-store request**. AEN-CML uses "Where is it in stock?", sees Laksam has 184, and orders a transfer. Laksam dispatches with challan, gate pass and carrier. Cumilla receives it and the mate is notified.
8. SSAE-CML raises a **purchase requisition**. It goes to AEN/SAEN Cumilla, then to DEN-1 Chattogram. When it is approved it shows "awaiting supply". Later a stock in against that requisition closes it.
9. On the 1st, the system drafts the **B.R.E/1730** return for November. SK checks it and SSAE submits it. The month locks and the PDF and Excel go to AEN-CML, SAEN-CML, DEN1-CTG, CE-E and ADG-INFRA.
10. **DEN-1 Chattogram** and **HQ** dashboards show value, below-reorder, trends, most-used items, dead stock and return status. Each sees only its own scope. AEN-CML tries to open a Feni document by URL and gets "not found".
11. On the **rail map**, HQ clicks the Laksam–Cumilla track. It shows the gauge, km, maximum speed and the responsible SSAE/WAY, AEN and DEN with names and phone numbers. Clicking an office opens its stock summary.
12. Everything switches between Bangla and English live. The mobile app works on a phone.

## 3. Scope
| In this PoC | Mocked | Later |
|---|---|---|
| Office hierarchy and organogram, office roles, mini HRM, gangs | SMS gateway (mock outbox; CloudXino adapter built, waiting for keys; BulkSMSBD / MiM SMS / SendMySMS stubs) | Real SMS gateway |
| OTP (email now, SMS mocked), notification matrix | Email: Mailpit in dev; Gmail SMTP when `EMAIL_MODE=gmail` | BR's own mail server |
| Item master (BR attributes), item clean-up, opening stock | | HRM integration (Smart HRM SSO) |
| Direct stock out/in, requisitions, return, recovered, damage, pool transfer, physical audit | | Barcode label printers (PDF labels now) |
| Store-to-store transfer, purchase requisition | | e-GP / procurement integration |
| Challan, gate pass, B.R.E/1730, monthly return workflow, 20 reports, scheduled reports | | Annual demand forecasting with AI |
| 8 dashboards, rail map (OSM data, self-hosted base map), mobile PWA | | Native Flutter app, push notifications |

## 4. User roles
Roles are created **per office** with the name `{POST}-{OFFICE_CODE}`. Each role has a **type**: *Monitoring* or *SSAE/WAY (end user)*. It also has a **dashboard type** and an **office scope**. By default the scope is the office subtree, and new offices under it are included automatically. The admin can add or remove offices.

| Post | Office level | Type | Dashboard | Key permissions |
|---|---|---|---|---|
| System Admin (`ADMIN`) | IT cell | — | Admin | offices, users, roles, items, master settings, notification matrix |
| DG, ADG-INFRA | HQ | Monitoring | HQ | view all; reports |
| CE (`CE-E`, `CE-W`), ACE | Zone | Monitoring | HQ (zone) | view zone; approve (when configured) |
| DEN (`DEN1-CTG`…) | Division | Monitoring | DEN | approve over-limit (tier 2), purchase requisition final, cross-AEN transfers, re-open month |
| AEN, SAEN (`AEN-CML`, `SAEN-CML`), one office | Sub-division | Monitoring | AEN/SAEN | approve over-limit (tier 1), order transfers, recommend PR, damage, audit adjustment. Who approves (AEN, SAEN or either) is a setting. |
| SSAE (`SSAE-CML`), Store In-Charge | SSAE/WAY | End user | In-Charge | everything in the store; approves the SK's work when enforcement is on; submits the monthly return |
| SK (`SK-CML`), Store Keeper / Computer Operator | SSAE/WAY | End user | Store Keeper | entries, drafts, print challans; issues after approval |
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

## 6. Main workflows (details in module docs)
- **Direct stock out:** receiver (gang member / employee / office use) → lines (item, pool, grade, qty) → work details (work type, line Up/Down/Yard, km from–to, description, recovered material expected) → limit check per line → [In-Charge approval if enforced] → [over-limit lines: AEN/SAEN → DEN tiers] → OTP to the issuing user (channel from settings) → posted, challan number → notification. Lines within the limit post without waiting for over-limit lines.
- **Requisition (mobile or office):** requester → [In-Charge approve / send back / forward up / reject, partial quantities] → Store Keeper issues (partial/full; nominated collector) → collected (OTP confirmation) → requester tracking.
- **Store-to-store transfer:** SSAE request → AEN/SAEN finder (offices in their scope) → order (goes to DEN when source and destination are under different AEN/SAEN offices) → source dispatches (challan + gate pass + carrier) → in transit → [inspection, if enforced] → destination receives (shortage recorded) → both notified.
- **Purchase requisition:** SSAE → AEN/SAEN → DEN (chain configurable; e.g. CE above an amount) → approved, awaiting supply → stock in against the PR (partial receipts) → closed.
- **Monthly return:** auto draft on day 1 → reminders from N days before the due date → SK checks → SSAE submits → month locked → PDF + Excel to every monitoring role whose scope includes the office → if not submitted by the due date, sent marked "Not submitted" → re-opening needs DEN approval.
- **Opening stock:** per office, entered on screen (all items list) or from the Excel template → In-Charge/AEN approval → locked → go live.
- **Return / recovered / damage / pool transfer / physical audit:** each with its approval chain from master settings.

## 7. Integrations
| System | Purpose | Demo | Later | Notes |
|---|---|---|---|---|
| Email | OTP, notifications, monthly returns | Mailpit; Gmail SMTP with `EMAIL_MODE=gmail` | BR mail server | Gmail sending limits apply |
| SMS | OTP, alerts | Mock outbox page | CloudXino (chosen); BulkSMSBD / MiM SMS / SendMySMS stubs | BTRC: local licensed A2P routes; Bangla content |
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
| # | Question | Answer | Date |
|---|---|---|---|
| Q1 | Meaning of "Sanction scale" | Probably the authorised maximum holding; make it configurable per item with a per-office override | 2026-12-17 |
| Q2 | Cox's Bazar vs Chakaria, SAEN-1 Kamalapur vs SAEN Dhaka | Use organogram v7 (Chakaria, SAEN Dhaka); everything editable | 2026-12-17 |
| Q3 | Real unit rates | BR will provide them; entered at opening stock and stock in | 2026-12-17 |
| Q4 | Gate pass format | No sample; use the challan layout with a "Gate Pass" title and gate-check fields | TBD (ask) |
| Q5 | Exact item code standard | None known; use `PW-{GROUP}-{####}` from the number series | 2026-12-17 |
| Q6 | Office coordinates | Taken from OSM station positions, to be confirmed by BR | TBD (ask) |
| Q7 | Demo VM and sub-domain | — | TBD (ask) |
