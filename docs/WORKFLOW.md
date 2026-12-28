# BR P-Way MMS: workflow and decisions

Decided by Shibly on 28 December 2026. This file is the source of truth. If code, an old document or an old decision (`D-BR-*`) says something else, this file wins.

This is the full workflow for all 49 SSAE/WAY stores, with every decision and its default setting. The rules come from Shibly’s answers and the two BR papers. Rows marked ◆ are defaults proposed with the plan. Build them as written; most can be changed later in master settings.

## Five confirmed points

Shibly confirmed these on 28 December 2026.

| # | Point | Decision |
|---|---|---|
| 1 | Direct stock out | AEN/SAEN approval is needed only above the limit |
| 2 | Who changes master settings | Only the Admin |
| 3 | Stock in | AEN/SAEN approves every stock in, except a transfer received in full and unused items coming back |
| 4 | Stock-out OTP | Goes to the SSAE. The keeper is a computer operator who works on the SSAE’s instruction. The SSAE can also make a direct stock out personally |
| 5 | B.R.E/1730 | Bangla headings, Bangladesh Railway emblem, five category sections in one PDF, separate quantity columns |

## Offices, people and login

Offices run in five levels: HQ, Zone (CE), Division (DEN), Sub-division (AEN/SAEN) and the store (SSAE/WAY). Gangs belong to a store. There are 26 stores in the West zone and 23 in the East.

| Person | What they do in the system |
|---|---|
| Mate, Keyman, Wayman | Ask for items, follow the request, return unused items |
| Store Keeper (SK) | Computer operator. Enters stock in and stock out as the SSAE instructs, prepares challans, counts stock |
| Store In-Charge (SSAE) | Approves requisitions, receives the OTP for every stock out, can make a direct stock out, submits the monthly return |
| AEN / SAEN | Approve every stock in and anything above a limit, order transfers |
| DEN | Approves purchase requisitions and re-opening a month, orders transfers between sub-divisions |
| CE, ADG, DG | See dashboards, reports and the map for their area |
| Admin | Offices, people, items, memo numbers and master settings |

**Office rules**

- Every store is shown as `SSAE/WAY-Cumilla`, never just “Cumilla”. The admin can change the format.
- Everyone sees only the stores under their own office.
- ◆ Either the AEN or the SAEN can approve; one is enough.
- ◆ When an SSAE, AEN, SAEN or DEN is on leave, an **acting person** is named with a start and end date. The OTP and approvals go to that person.
- ◆ If a store has no keeper, the SSAE can do the keeper’s work.
- ◆ The four proposed stores cannot hold stock until the admin makes them active.

**Login rules**

- **Website, first login:** mobile number, OTP, then the person sets a password.
- **Website, every later login:** mobile number and password, then an OTP. The OTP is sent only after the password is right.
- The Admin can change in master settings when the website asks for the OTP: at every login (default), or only in a new browser and after 30 days. For the Admin role it is always at every login.
- **Forgotten password:** mobile number, OTP, new password. All other sessions of that person end.
- **Phone app:** mobile number and OTP at the first login, then a 6-digit PIN or fingerprint opens the app. A new OTP is needed every 30 days, or on a new phone. The app has no password.
- ◆ The website session closes after 30 minutes without use.
- ◆ A password has at least 8 characters, for the Admin at least 12.
- ◆ If SMS is down, officers can get the code by email.
- ◆ Five wrong passwords or codes lock the login for 15 minutes.

## Stock in

Every stock in is approved by AEN/SAEN before it counts as stock.

- The keeper enters the source, the real date received, the supplier, the voucher number, the items and photos of the papers.
- The SSAE checks it and sends it. If the SSAE entered it, this step is skipped.
- The AEN or SAEN approves, sends back or rejects it, with a reason.
- The stock is added and can be issued.

| Decision | Rule |
|---|---|
| Kinds of stock in | Against a purchase requisition, project, contract, section rehabilitation, recovered material, direct |
| While waiting | ◆ Shown as “waiting for approval”. It cannot be issued |
| Wrong quantity | ◆ AEN/SAEN sends it back. They do not change the quantity, because it is what was physically received |
| Papers | ◆ At least one photo or PDF is required, except for recovered material |
| Rate | ◆ Required for purchased material, optional for recovered and project material |
| No answer | ◆ Reminder after 1 day. After 3 days the DEN is told and can approve |

## Direct stock out

The SSAE confirms every stock out with an OTP. AEN/SAEN approval is added when an item is above the limit. The keeper or the SSAE can enter it.

```mermaid
flowchart TD
  A[Requisition: SSAE approves] --> C[Items prepared]
  B[Direct stock out: keeper or SSAE enters] --> L{Above the limit?}
  L -- yes, that line only --> N[AEN/SAEN decides]
  L -- no --> C
  N -- approved --> C
  C --> O[OTP goes to the SSAE]
  O --> P[Correct OTP: stock drops, challan number given]
  P --> Q[Receiver gets a message, challan printed]
```

| Decision | Rule |
|---|---|
| One challan | Can carry several items for one receiver |
| What is entered | Receiver, gang, items, category, condition, quantity, kind of work, line, km from and to |
| AEN/SAEN approval | Three choices: no approval, only above the limit (default), every issue |
| What the OTP message says | ◆ Receiver, number of items and the main item, so the SSAE knows what is being confirmed |
| OTP life | ◆ 5 minutes, one code per challan, a new one after 60 seconds |
| When stock drops | Only after the correct OTP. The challan number is given at the same moment |
| Receiver | ◆ Gets a message with the challan number and items |
| Extra check | ◆ AEN/SAEN get one daily list of all stock out in their stores, because the SSAE can issue without a second person |
| Old material expected | The issue shows “recovery due” until the old material is received or the SSAE closes it with a reason |

## Real date and late entry

Every stock in and stock out has a **real date** and an **entry date**. Reports and the monthly return use the real date.

- Material received on 29 November and entered on 2 December counts in November, if November is not submitted.
- If November is already submitted, the entry goes into December with the remark “late entry, 29 November”. The other way is for the DEN to re-open November.
- ◆ A future date is refused.
- ◆ A date more than 3 days old needs a reason.
- ◆ A late entry is refused if it would make the stock negative on any day since then.

## Requisition and limits

A requisition within the limit needs only the SSAE. Above the limit it also goes to AEN/SAEN.

- The mate or keyman picks items, quantity, kind of work and km in the app. The keeper can also enter it for them. ◆ If the SSAE enters it, AEN/SAEN approves it instead of the SSAE.
- The SSAE approves, approves less, sends back or rejects.
- If a line is above the limit, AEN/SAEN decides on that line. The other lines continue.
- The keeper prepares the items and the requester is told they are ready.
- The SSAE’s OTP confirms the stock out and the challan is printed.

**How limits work**

- A limit is set for each **post and item**, both per issue and per month. A mate and a keyman can have different limits.
- Example only: Elastic Rail Clip, mate 200 per issue and 800 per month, keyman 50 per issue and 150 per month.
- ◆ The first limit found is used, in this order: the person’s own limit, post and item, post and stock category.
- ◆ If no limit is set, the SSAE decides alone.
- ◆ The month is the calendar month of the real date. Requests already approved but not yet collected are counted. Unused items returned are given back to the limit.
- ◆ Direct stock out uses up the same monthly limit, so both routes add to one figure.
- ◆ The SSAE can cut a request down to the limit and issue it at once, without waiting.
- SSAE approval of requisitions is on by default and can be turned off in master settings.

## Store-to-store transfer

One transfer order and one challan can carry several items.

- The SSAE asks for the items that are short.
- The AEN/SAEN sees which stores have spare stock and orders the transfer.
- The sending store prepares it. The sending SSAE’s OTP confirms dispatch, and the challan and gate pass are printed.
- The stock shows as “on the way”. It belongs to neither store’s usable stock.
- The receiving store counts each item and receives it.
- If anything is short or damaged, AEN/SAEN approves the difference. If all is correct, no approval is needed.

| Decision | Rule |
|---|---|
| Stores under different AEN/SAEN | The DEN orders it |
| Stores under different DEN | ◆ The CE orders it |
| East zone to West zone | ◆ The CE of the sending zone orders it |
| Challan remarks | Name the officers who ordered it, as on the real Tongi challan |
| Inspection on arrival | ◆ Off by default, can be turned on per store |
| Sending to a store that is not live yet | ◆ Closed when the signed paper challan is uploaded |

## Other store work

| Work | Who starts | Who approves | Result |
|---|---|---|---|
| Purchase requisition | SSAE | AEN/SAEN, then DEN. ◆ Also CE above BDT 20 lakh | Waits for supply. Closes when all is received |
| Unused items returned | Requester or keeper | SSAE | Goes back to the same category |
| Recovered old material | Keeper | AEN/SAEN, as stock in | Goes to S A Return as S/H or U/S |
| Damage or loss | Keeper or SSAE | AEN/SAEN | ◆ Blocked at once, written off after approval |
| Move between stock categories | Keeper or SSAE | ◆ AEN/SAEN | Moves with its own number |
| Physical count | Keeper counts, SSAE checks | AEN/SAEN | Difference is corrected with a reason |
| Opening stock | Keeper, on screen or by Excel | SSAE checks, AEN/SAEN approves | Locked, and the store goes live |

**Rules for all approvals**

- Nobody approves their own entry. The stock-out OTP is a confirmation, not an approval.
- ◆ Send back and reject always need a reason.
- Nothing posted is deleted. A mistake is corrected by a reversal, which stays visible.
- ◆ A reversal by the store needs AEN/SAEN approval.

## Memo number management

Each store has its own official memo number, set by the admin. The system adds a running issue number at the end.

The number on the real challan, `৫৪.০১.০০০০.২০৭.৫৩.০০৩.২৩`, has the same shape as the 18-digit government file number. A newer 22-digit format is described under the Secretariat Instructions 2024. BR must say which one its stores use, so the feature supports both.

| Part | On the challan | 18-digit | 22-digit |
|---|---|---|---|
| Ministry | ৫৪ | 2 | 2 |
| Department | ০১ | 2 | 2 |
| Area code | ০০০০ | 4 | 4 |
| Office | ২০৭ | 3 | 3 |
| Branch | not used | none | 3 |
| Subject | ৫৩ | 2 | 2 |
| File serial | ০০৩ | 3 | 4 |
| Year file opened | ২৩ | 2 | 2 |

- The admin fills in each part per store and sees a preview before saving.
- ◆ Each kind of paper can have its own file number: challan, gate pass, transfer order, monthly return.
- ◆ The issue number is added after a dot, for example `….২৩.১২৩`. Without it, many challans would share one number.
- ◆ The issue number restarts on 1 January. A number is never used twice, and a cancelled number stays in the register as cancelled.
- ◆ Two stores cannot have the same memo number.
- ◆ A change starts from a chosen date. Old papers keep their old number.
- ◆ A store cannot go live until its memo number is set.

## Challan

The layout follows the real Tongi challan.

- **Top:** government line, office of the SSAE/WAY, place, memo number, date, receiver.
- **Table:** serial, item, condition, quantity in figures and Bangla words, remarks.
- **Bottom:** receiver, representative and supplier, each with a signature space.
- ◆ A small QR code lets anyone check that the challan is genuine.

## Monthly return B.R.E/1730

The current print does not match BR’s form, so it will be rebuilt from the sample.

| Part | Decision |
|---|---|
| Heading | Bangla, with the Bangladesh Railway emblem |
| Sections | Five stock categories: Imprest, S A Return, Consumable, Petty, Relief Train |
| File | ◆ One PDF. Each category starts on a new page with its own serial numbers |
| Columns | Same order as the sample, with a separate Quantity column for receipts and for issues |
| Items shown | Every item with stock or movement in the month |
| Sanction scale | ◆ Filled from the condition: New 65, S/H 60, U/S 50, as in the sample. The admin can change it per item or store |
| Sanction scale use | ◆ Printed only. It does not block or warn until BR confirms what it means |
| Signatures | ◆ Keeper, SSAE and AEN/SAEN on the last page |
| Excel | ◆ Same columns, one sheet per category |

**Monthly steps**

- The system makes the draft on the 1st.
- The keeper checks it and the SSAE submits it.
- The month locks, and the PDF and Excel go to AEN/SAEN, DEN, CE and HQ.
- ◆ The due date is the 20th. Reminders start 5 days before. A late return is shown as “not submitted”.
- Only the DEN can re-open a month, with a reason.

## Rail map

The map works like the IndiaRailInfo screens, with BR’s stores and people added.

| In the screenshots | In this system |
|---|---|
| Real curved track | Real track shape for all of Bangladesh, included in the installation |
| Every station with its name | All stations in the map data. Junctions show first, the rest when zooming in |
| Track colour by type | Colour by gauge. Double line and closed or planned line look different |
| Click a track: outline and popup | The section is outlined. The popup shows from, to, single or double, speed, length, number of stations |
| Station page | Photo, Bangla and English name, code, type, platforms, height, division, stations before and after |
| Speed on the line | Shown where BR gives the figure, otherwise left out |
| Satellite button | ◆ Later. It needs internet and an outside provider |

**Added for BR**

- Clicking a track also shows the responsible SSAE/WAY, AEN/SAEN, DEN and gangs, with a call button.
- Clicking a store shows its stock value, low items, monthly return status and people, if the user is allowed to see that store.
- ◆ Track and stations come from OpenStreetMap, with its credit shown. IndiaRailInfo’s data and photos are not copied.
- The admin can correct any station, track detail, photo or store boundary on the map.

## Flutter app

Android first, installed from an APK file, for every role including top management. iPhone users use the website for now.

| Work | Without internet |
|---|---|
| Look at items and the last known stock | Yes, with the time of the last update |
| Write a requisition, stock in, stock out or count | Saved on the phone as “not sent” |
| Approve or reject | No |
| Confirm a stock out by OTP, get a challan number | No. It is done when the store is online |
| Map and dashboards | ◆ Last loaded view only |

- When the phone is online again, saved work is sent by itself and checked again. If stock has changed, the person is told and nothing is posted.
- ◆ Saved work is never sent twice and is kept until the server accepts it.
- ◆ The app checks for a new version at start. An old version can be blocked by the admin.
- The app replaces the current mobile web pages.

## Messages

◆ OTPs go by SMS. Other messages go to the phone by Firebase push and to the bell icon. SMS is used for other messages only when the person has no app.

| Event | Who is told |
|---|---|
| Something waits for approval | The approver |
| Approved, sent back or rejected | The person who sent it |
| Items ready, or issued | Requester |
| Transfer ordered, sent or received | Both stores and the officer who ordered it |
| Stock below reorder level | SSAE and AEN/SAEN |
| Monthly return submitted | AEN/SAEN, DEN, CE and HQ, with the PDF by email |

## Public home page

The home page shows the system name with the login box, notices, forms and guides, the app download, how the work flows, a searchable list of SSAE/WAY offices and help contacts. It never shows stock, people’s names or their phone numbers, and it does not mention the rollout phases.

## Top management dashboards

DG, ADG and CE each get a home page with KPIs and trends. The figures, formulas and targets are in `docs/KPI.md`.

| Person | Area | Extra on the home page |
|---|---|---|
| DG | All stores | Map of store condition |
| ADG (Infrastructure) | All stores | Map, and the DEN comparison table |
| CE | Own zone only | Waiting decisions: purchase requisitions above BDT 20 lakh, transfers between DENs |

- Four tabs: summary, stock and supply, speed of work, comparison of offices.
- Filters: zone, DEN, last 6 or 12 months. A CE has no zone filter.
- Clicking a KPI opens the tab that explains it. Clicking a DEN shows its stores. Clicking a store opens it on the map.
- ◆ A “remind” button sends a message to the DENs whose stores have not submitted the monthly return, at most once a day.
- ◆ DG and ADG only look. They approve nothing in this system.
- ◆ On the 5th of each month the summary for the finished month goes by email as a PDF to DG, ADG and CE.
- A DEN sees only the DEN’s own stores.

## Master settings

Only the Admin can change these, and no developer is needed. “Per store” means one store can differ from the general rule.

| Setting | Default | Per store |
|---|---|---|
| **Approvals** |  |  |
| Requisition needs SSAE approval | On | Yes |
| Direct stock out needs AEN/SAEN approval | Only above the limit | Yes |
| Stock in needs AEN/SAEN approval | On, for each kind | Yes |
| AEN, SAEN or either can approve | Either | Yes |
| Approval steps for each kind of paper | As in this plan | No |
| Extra DEN step for large excess | Off | No |
| Purchase amount that also needs the CE | BDT 20 lakh | No |
| Inspection when a transfer arrives | Off | Yes |
| Reminder, and when the DEN can act | 1 day, 3 days | No |
| **Limits** |  |  |
| Limits per post and item, per issue and per month | Empty | Yes |
| Limit for one person | Empty | Yes |
| Reorder level per item | Empty | Yes |
| Sanction scale | New 65, S/H 60, U/S 50 | Yes |
| **OTP and login** |  |  |
| OTP on every stock out | On | No |
| Who gets the stock-out OTP | SSAE | Yes |
| OTP by SMS or email | SMS | No |
| Login again on the phone after | 30 days | No |
| Website asks for the OTP | At every login | No |
| OTP again in a known browser after (only for the choice “new browser”) | 30 days | No |
| **Dates and monthly return** |  |  |
| Reason needed for a late entry after | 3 days | No |
| Draft day, due day, reminder | 1st, 20th, 5 days before | No |
| Who receives the monthly return | AEN/SAEN, DEN, CE, HQ | No |
| Who can re-open a month | DEN | No |
| **Papers and names** |  |  |
| Memo numbers | Must be filled in | Yes |
| Store name format | `SSAE/WAY-{name}` | No |
| Challan remarks wording | Built-in Bangla sentence | No |
| Print the QR code | On | No |
| **Messages and app** |  |  |
| Who is told about each event, and how | As in this plan | No |
| Message wording, Bangla and English | Built-in | No |
| Requesters see exact stock | Off, they see in stock, low or none | Yes |
| Oldest app version allowed | Latest | No |
| **Management dashboards** |  |  |
| Which items are critical | Every item with a reorder level | No |
| Targets and warning levels of each KPI | As in `docs/KPI.md` | No |
| Monthly summary by email | On, 5th of the month | No |

**How settings behave**

- ◆ A change applies to new papers. Papers already in progress keep the old rule.
- ◆ Every change needs a reason and is kept with the old value, the person and the time.
- ◆ Each setting has one line in plain Bangla and English that says what will happen.
- ◆ Each setting has a test that turns it on and off and proves the result.

**Not changeable**

- Stock cannot go below zero.
- Posted records are reversed, never deleted.
- Every change is logged.
- Nobody approves their own entry.
- People see only the stores under their office.
- A submitted month is locked until the DEN re-opens it.

A completely new kind of paper or a new process still needs a developer.

SMS and Firebase keys, passwords and server addresses stay in `.env`, not on this screen.

## Rollout

The whole system is built once for all 49 stores. Only the start date differs.

| Phase | Stores |
|---|---|
| 1 | All 26 West zone SSAE/WAY |
| 2 | All 23 East zone SSAE/WAY |

- Every store starts with fresh opening stock. Old stock, requisitions and test users are not carried over.
- ◆ The admin turns each store live one by one. A store is ready when its people, memo number and approved opening stock are in place.
- ◆ A live store can still send items to a store that is not live, using the paper challan. A store that is not live shows as “not started” on dashboards.

## Rules for the build

- The look and the wording of every screen follow `docs/mockup/theme.html`.
- BR P-Way becomes its own project. The link to the old base product, its name, its wording and the change requests to it are removed, and all code can be edited directly.
- All current features stay.
- Our own login (mobile number, password, OTP) replaces Keycloak.
- ◆ No “Left TBD”. A step is finished only when nothing in it is open.
- If a small detail is missing here, the builder follows the closest rule and lists it under “Decisions to review” in `TODO.md`. It does not stop to ask.
- ◆ The builder stops and asks only if the choice affects stock figures, approvals, money or stored data.

## Open points for BR

None of these stops the design. Each has a default that can be changed later in settings.

| Question for BR | Used until BR answers |
|---|---|
| Is the memo number 18 or 22 digits, and what is each store’s number? | Both supported. Numbers are needed before a store goes live |
| Is the 65 / 60 / 50 sanction scale real, and what does it mean? | Printed, with no warning or block |
| Is store DA called “Dhaka” or “Kamalapur”? | `SSAE/WAY-Kamalapur` |
| What are the real limits for each post and item? | No limit, the SSAE decides |
| What are the speeds, platforms and store boundaries for the map? | Map data where it exists, blank otherwise |
| Is the cleaned item list correct? | The 526-row list after joining duplicates. No office items |
| Can the Bangladesh Railway emblem be used on the system and papers? | Used as asked, permission to be confirmed |
