# User manual: BR P-Way MMS

P-Way Material Management System of Bangladesh Railway. This manual tells each person what they can do, step by step, with a flowchart for every workflow. The test steps (IDs `TC-…`) and the test run log are in `docs/TEST-CASES.md`.

> ⚠️ **Demo only.** The numbers and the password in section 2 are created by `seed_br_demo` for the local demo. Never use them on a real server and never write a real password here; real secrets live in `.env`.

## Contents
1. [How the system works](#1-how-the-system-works)
2. [Sign-in and demo users](#2-sign-in-and-demo-users)
3. [Screen basics](#3-screen-basics)
4. [Guide by role](#4-guide-by-role)
5. [Workflows with flowcharts](#5-workflows-with-flowcharts)
6. [Administration](#6-administration)
7. [Resetting and loading the demo](#7-resetting-and-loading-the-demo)
8. [Demo script (12 steps)](#8-demo-script-12-steps)
9. [Phone app](#9-phone-app)
10. [Problems and answers](#10-problems-and-answers)

---

## 1. How the system works

Stock is kept per **store (SSAE/WAY) + item + category + condition**.

- **Category** (pool): Imprest, S A Return, Consumable, Petty, Relief Train.
- **Condition** (grade): New, S/H, U/S.
- **Stock states** (six): free, reserved, quality inspection, blocked, returns, in transfer.
- Offices form a tree: HQ → Chief Engineer zone → DEN (division) → AEN/SAEN (sub-division) → SSAE/WAY (store). Every person sees only their own office and the offices below it.
- Each issue or transfer gets a **challan number**: the memo number of the store and an issue number, for example `54.01.0000.207.53.003.23.12`. The issue number starts at 1 every 1 January. It is the "Voucher" of the monthly return B.R.E/1730.
- Printed forms (challan, gate pass, B.R.E/1730) are always in Bangla.

```mermaid
flowchart TD
  HQ[HQ: ADG Infra] --> CE[Chief Engineer zone: CE-E / CE-W]
  CE --> DEN[DEN division: DEN1-CTG ...]
  DEN --> AEN[AEN / SAEN sub-division: AEN-CML, SAEN-CML]
  AEN --> SSAE[SSAE/WAY store: In-Charge SSAE + Store Keeper SK]
  SSAE --> GANG[Gangs: Mate, Keyman, Wayman]
```

### Who approves what

```mermaid
flowchart LR
  SK[Store Keeper enters] --> IC{Store In-Charge approval ON?}
  IC -- yes --> ICA[Store In-Charge approves]
  IC -- no --> LIM
  ICA --> LIM{Line over the issue limit?}
  LIM -- no --> READY[Ready to hand over]
  LIM -- yes, tier 1 --> AEN[AEN / SAEN approves]
  AEN -- over tier 2 --> DEN[DEN approves]
  AEN --> READY
  DEN --> READY
```

The switches, limits and chains are business settings (Store settings page), not code. Lines within the limit are never held back by over-limit lines: they are split and issued separately.

---

## 2. Sign-in and demo users

### How to sign in
1. Open the system (local demo: `http://localhost:38080`).
2. Enter your **mobile number** (11 digits, Bangla digits are fine) and **password**.
3. Enter the **six-digit code**. It comes by SMS. As long as no SMS provider is set up it comes by e-mail (local demo: Mailpit, `http://localhost:38025`), or, for a person without an e-mail address, in the mock SMS outbox (`br.admin` → Master settings → Mock SMS outbox; no real SMS is sent).
4. No code after a minute? Ask for a **new code**, or press **Send the code by e-mail**.
5. Five wrong passwords or codes lock the login for 15 minutes. It opens by itself.
6. The page logs out after 30 minutes without use.

**First login:** press **First login** on the login page, enter your number, then the code, then choose a password (at least 8 characters, for the Admin 12). Everybody who used the system before December 2026 does this once. **Forgotten password:** the same steps under **Forgot your password?**; all your other logins end.

```mermaid
flowchart TD
  A[Open the system] --> B[Mobile number + password]
  A -- first login or forgotten password --> F[Mobile number]
  F --> G[Enter the six-digit code]
  G --> H[Choose a password]
  H --> E
  B -- wrong --> B
  B -- right --> C[Code sent by SMS or e-mail]
  C --> D[Enter the six-digit code]
  D -- wrong --> D
  D -- right --> E[Your dashboard]
  B -- 5 wrong in all --> L[Locked for 15 minutes]
  D -- 5 wrong in all --> L
```

A new user gets a **message** that names the first login page.

### Demo users
Password for all: `Demo@BR-12345`.

| Role | Mobile number (login) | Name in this manual | Office | What this person can do |
|---|---|---|---|---|
| System Admin | `01700000001` | `br.admin` | HQ | Organogram (offices), Users & roles, Gangs, Item master and clean-up, Store settings, Notification matrix, Message wording, Delivery log, Audit log, Mock SMS outbox. Every permission, whole organisation. |
| HQ, ADG Infrastructure | `01700000002` | `adg.infra` | HQ | Sees every store: HQ dashboard, rail map, all reports, approvals when set. |
| Chief Engineer East | `01711000555` | `ce.east` | CE East | Zone dashboard, reports and map of the zone; monthly return copies. |
| DEN | `01711000990` | `den1.ctg` | DEN-1 Chattogram | Division dashboard; approves over-limit issues (tier 2) and the final step of purchase requisitions; transfers between stores of different AEN/SAEN; re-opens a locked month. |
| AEN | `01715000789` | `aen.cml` | AEN/SAEN Cumilla | Approves over-limit issues (tier 1), recommends purchase requisitions, finds stock and orders transfers, approves damage and audit differences. |
| SAEN | `01713000332` | `saen.cml` | AEN/SAEN Cumilla | Same office as the AEN, second role. Who approves (AEN, SAEN or either) is a setting. |
| Store In-Charge (SSAE) | `01711000121` | `ssae.cml` | SSAE/WAY Cumilla | Everything in the store; approves the keeper's work when the switch is on; asks for transfers; creates purchase requisitions; checks and submits the monthly return. |
| Store Keeper (SK) | `01819000456` | `sk.cml` | SSAE/WAY Cumilla | Direct stock out, stock in, requisition hand-over, returns, drafts, challans; issues only after approval. Can open the item list read only (More > Item master). |
| Store In-Charge / Keeper, Laksam | `01711000122`, `01819000457` | `ssae.lkm`, `sk.lkm` | SSAE/WAY Laksam | The other store of the transfer story: dispatch, challan, gate pass. |
| Requester (Mate, Gang 74) | `01730000228` | `01730000228` | Gang 74, Cumilla | Phone app only: makes requests, tracks them, sees own requests. Code arrives by SMS (mock outbox). |

---

## 3. Screen basics

- **Blue bar:** emblem, name of the system, your office, **Messages** with the number of unread ones, and your name. Click your name for the text size **A- A A+**, the language **বাংলা / EN** (every label, number and date changes), your messages, the sign-in code, help and **Sign out**.
- **Row of words under the yellow line:** shows only what your role may use. The word of the open page is underlined. Pages used less often are behind **More**, the pages of the Admin behind **Master settings**. On a narrow screen the row can be pushed sideways.
- **Dates:** pick a day, or type it as dd/mm/yyyy with Bangla or English digits.
- **Approvals page:** one inbox for everything that waits for your answer. Each row has **View**, **Approve**, **Send back** and **Reject**. A comment typed above the list is kept with your answer.
- **Help** (`/br/help`) has a short guide for each task inside the system.
- Quantities may have decimals. Rails are entered and printed as feet-inches (for example `712'-0"`).

---

## 4. Guide by role

### 4.1 Store Keeper (SK)
Menu: Home, Approvals, Stock out, Requisitions, Stock in, Transfer, Current stock, Monthly return, Returns and recovered, Damage, Purchase requisition, Stock count, Reports, Rail map. Behind More: Memo register, Opening stock, Item master, Organogram.

| Task | Where | Short steps |
|---|---|---|
| Give material to a gang by phone | Stock out | Receiver → items and quantity → work → Issue with OTP → type the code the SSAE got; lines over the limit later from "Issues in progress" |
| Receive material | Stock in | Choose the source (purchase requisition, project, contract, return after work, direct) → items, rate → attach papers → Submit |
| Hand over an approved requisition | Requisitions → To issue | Open → Items are ready → Issue with OTP → type the code the SSAE got → Confirm → Print |
| Take back material | Returns and recovered, or Damage | Return unused / Recovered / Damage / Category move |
| Receive a transfer | Transfer → Open | Count each item: received good, damaged; short or damaged needs a reason → Received |
| Send a transfer | Transfer → Open | Choose the carrier → Items ready, send the code to the SSAE → type the code → Print challan and gate pass |
| Count the store | Stock count | Start count → type counted figures → Save counts → Send for approval |
| Prepare the monthly return | Monthly return | Check the month → Mark as checked |

### 4.2 Store In-Charge (SSAE)
Same menu plus approval work. Approves what the keeper sends (when the switch is on), asks for transfers (Requisitions → Ask for a transfer), writes purchase requisitions, submits the monthly return. What an In-Charge writes goes to the AEN/SAEN; nobody approves an own paper.

### 4.3 AEN / SAEN
Approvals (over-limit issues, purchase requisitions step 1, damage, audit differences), Transfer (find stock in other stores, order), Reports, Current stock, Rail map, Organogram.

### 4.4 DEN, Chief Engineer, HQ
Dashboards of the division, zone or whole railway; reports; rail map; approvals of the final step (DEN). They see only their own subtree.

### 4.5 Requester (phone app)
Described in section 9.

### 4.6 System Admin
Described in section 6.

---

## 5. Workflows with flowcharts

### 5.1 Direct stock out (issue by phone, without a requisition)

```mermaid
flowchart TD
  A[Keeper: Direct stock out] --> B[Step 1 Receiver: gang member, other employee or office use]
  B --> C[Step 2 Items and quantity]
  C --> D[Step 3 Work: type, section, km from-to, recovered material]
  D --> E[Step 4 Check and send]
  E --> G{Lines over the limit?}
  G -- no --> J[Code sent to the SSAE, with receiver and items]
  G -- yes --> I[AEN / SAEN approves the over-limit lines]
  I --> H[Keeper: Issues in progress, Issue with OTP]
  H --> J
  J --> K{SSAE}
  K -- tells the code --> L[Enter code, Confirm]
  K -- not my instruction --> X[Cancelled, the keeper is told]
  L --> M[Challan number, print challan in Bangla]
  M --> N[Stock goes down, the receiver gets a message]
```

Notes
- The warning "Above the limit. Limit 500 per issue, asked 800" shows before sending; the over-limit part goes up, the rest is not held.
- The code goes to the SSAE, or to the person who acts for them, also when the SSAE writes the paper. The keeper asks for it (by phone) and types it.
- SSAE not reachable: press **Later**. The paper stays under "Issues in progress"; ask for a new code there with **Issue with OTP**.
- SSAE did not order it: open Stock out (on the phone: Quick stock out) → "Issues in progress" → **Not my instruction**.
- "Day the material left the store" is today unless you change it.
- Each morning the AEN and SAEN get the list of everything that left their stores the day before.
- The Admin decides under Master settings whether the AEN/SAEN is asked never, above the limit or always.
- A part can be **Cancelled** in "Issues in progress" before it is handed over.
- Work types fill a Bangla description by themselves; km can be typed as decimals (a `298/1` notation is awaiting a decision from Bangladesh Railway).

### 5.2 Requisition from the phone and hand-over

```mermaid
flowchart TD
  A[Mate: New request in the phone app] --> B[Send request]
  B --> C[SSAE approves in Requisitions or on the phone]
  C --> L{Line above the limit?}
  L -- yes --> M[AEN or SAEN decides on that line]
  L -- no --> D{Stock enough?}
  M --> D
  D -- yes --> E[Keeper: Items are ready, the mate is told]
  D -- no, part --> F[Approve what is in stock, Ask for a transfer for the rest]
  F --> T[Transfer workflow 5.4]
  E --> G[Keeper: Issue with OTP]
  G --> H[SSAE gets the code and tells it to the keeper]
  H --> I[Keeper types the code, Confirm]
  I --> J[Stock goes down, challan is printed]
```

Lines within the limit do not wait for the AEN/SAEN: they go on under a number of their own, and each page links to the other. Did the SSAE not order it? **Not my instruction** puts the items back. The Admin can switch the approval of the SSAE off for a store (Store settings); lines above the limit still go to the AEN/SAEN.

Partial issues are allowed (put 5 of 8 ready, the rest later). Unused material comes back through **Returns → Return unused** against the same requisition.

### 5.3 Returns, recovered material, damage, category move

```mermaid
flowchart TD
  R[Returns] --> U[Return unused: against a requisition or a challan]
  U --> UI[Store In-Charge agrees]
  UI --> UB[Free stock again, in the category it left from]
  R --> V[Recovered: against a challan, condition S/H or U/S]
  R --> D[Damage or loss, with photos: quantity blocked at once]
  R --> M[Category move: between categories with a challan]
  V --> IC[Store In-Charge checks]
  IC --> IA[AEN / SAEN approves]
  IA --> S[Stock in S A Return, U/S]
  M --> MA[AEN / SAEN approves]
  MA --> MS[Moved, challan number]
  D --> A[AEN / SAEN answers]
  A -- yes --> W[Written off]
  A -- refused --> B[Comes back to stock]
```

**Unused items:** the requester asks on the phone or the keeper writes it. They count as stock, and no longer in the monthly limit, once the SSAE agrees; when the SSAE wrote it the AEN/SAEN answers. The list under the form shows how far each one is.

**Old material:** the tab **Recovered** shows for each issue what was given and expected, what came back unused, as S/H and as U/S, and what is still open. If no more will come, the SSAE presses **Stop waiting** and gives the reason.

**Several items:** a damage report or a category move takes as many items as needed (**Add an item**) under one paper and one answer.

**Sent back:** the paper shows the answer. An unused return is corrected in its row of the list. A damage report or a category move is corrected in the same tab with **Correct** and **Send again**; its stock stays blocked meanwhile.

**A posted paper was wrong:** open its list (receipts, challans, damage reports, moves, counts) and press **Ask for reversal**, with a reason. The AEN/SAEN answers under Approvals. After the yes the opposite entry is posted; the paper and its reversal both stay in the list. The requests of the store are under **Returns → Reversal**.

**Nobody answers:** the approver is reminded every day. After three days the DEN can answer a stock in, requisition, damage report, category move or count too. Both numbers are master settings.

### 5.4 Store-to-store transfer

```mermaid
flowchart TD
  A[SSAE or keeper: request with one or more items] --> B[AEN / SAEN: Find stock]
  B --> C{Is it in a store under them?}
  C -- no --> D[Send on: DEN, then CE, then the CE of the other zone] --> B
  C -- yes --> E[Order: quantity of each item, wording, carrier]
  E --> F[Sending store: carrier, Items ready, send the code to the SSAE]
  F --> G[Code typed: challan, gate pass, stock is on the way]
  G --> H{Is the receiving store live?}
  H -- no --> I[Sending store attaches the signed challan and closes the transfer]
  H -- yes --> J[Receiving store counts each item: good, damaged]
  J --> K{All correct?}
  K -- yes --> L[In stock at once, nobody approves]
  K -- no --> M[Good part in stock, the rest waits for the AEN / SAEN]
```

- **Who orders:** the officer over both stores. The same AEN/SAEN: that officer. Another AEN/SAEN: the DEN. Another DEN: the CE. East and West: the CE of the zone that sends.
- **A store that is not live yet** has no users, so the officer who orders for it presses **Request transfer** and writes the request in its name. A live store asks for itself.
- **"Not my instruction":** the SSAE of the sending store can stop a transfer before the code is typed. The items stay, the keeper is told.
- **The AEN/SAEN refuses a difference:** the receiving store opens the transfer, enters what was found since and says what happened.
- **Inspection on arrival** is off. The Admin can switch it on per store, and the officer can ask for it in the order.

### 5.4a Entering a paper late
- Set the real day in "Received on" (stock in) or "Day the material left the store" (direct stock out). A day to come is refused.
- More than three days late: a field for the reason opens. The approvers read it.
- The paper counts on its real day. When the return of that month is submitted, it counts today and the return of this month shows "বিলম্বিত এন্ট্রি" with the real day. If it must go into the old month, the DEN opens that month again first.
- "On 25/11/2026 the store had only 10 …": on that day there was less than you want to send out. Check the day and the quantity, or enter the missing receipt first.

### 5.5 Purchase requisition and stock in against it

```mermaid
flowchart TD
  A[SSAE: Items to buy, change the quantities, write why] --> B[Keep as a draft]
  A --> D
  B --> C[Send for approval]
  C --> D[AEN / SAEN step 1]
  D --> E[DEN step 2]
  E --> F[Awaiting supply]
  E -->|above 20 lakh, or a rate is missing| E2[CE step 3]
  E2 --> F
  F --> G[Keeper: Stock in, Against purchase requisition, attach contract papers]
  G --> H[Store In-Charge checks]
  H --> HA[AEN / SAEN approves]
  HA --> I[Stock goes up, requisition Closed]
```

**Items to buy** lists what lies below its reorder level. The quantity is a suggestion: three months of use plus the reorder level, minus the stock and what is asked already. Change it, or empty the box to leave the item out. **Ask for other items** is for what is not on the list. A rate nobody knows stays empty; it is shown as "No rate" and the CE decides too. The keeper reads the requisitions and receives the items, but does not start one.

An item can be asked for only in a category where the store holds it (for example Imprest is refused for the clips).

### 5.6 Physical audit

```mermaid
flowchart TD
  A[Start a count: category, team] --> B[Print count sheet]
  B --> C[Enter counted quantity, reason for a difference]
  C --> D[Save counts]
  D --> E[Send for approval]
  E --> F[Store In-Charge step 1]
  F --> G[AEN / SAEN step 2]
  G --> H[Differences are posted as stock adjustments]
```

**Less found than is free:** some of the stock may be held for a requisition or a stock out. The approval writes the loss down all the same and ends that hold, the newest first. The sheet names those papers: look at them again, the items are not there.

Rails are printed in feet and inches.

### 5.7 Monthly return (B.R.E/1730)

```mermaid
flowchart TD
  A[Monthly return: choose month] --> B[Keeper checks: Mark as checked]
  B --> C[Store In-Charge: Submit]
  C --> D[Month is locked for this store]
  D --> E[PDF and Excel made, mailed to AEN/SAEN, DEN, Chief Engineer, ADG]
  D --> F[SSAE asks with a reason, the DEN re-opens]
  F --> B
  G[After the 20th] --> H[Shown as not submitted, can still be sent]
```

- The draft is there on the 1st. Reminders come every day from 5 days before the 20th.
- **Still waiting for this month** lists stock in and stock out of that month which nobody approved or handed out yet. Press one to finish it. You can also submit without them: they then count in the month they are posted, as a late entry.
- **Submitted versions** keeps the PDF and Excel of every submit as they were sent. When the DEN re-opens the month and it is sent again, both versions stay, with the reason.
- The Admin chooses who receives the return: Master settings > Who receives the monthly return.
- The tabs show the paper of one stock category. **PDF** and **Excel** give the whole return: five categories, each with its own pages or sheet.
- Each paper of an item has its own line. A late entry says so under "মন্তব্য".
- The sanction scale is filled in by condition: new 65, S/H 60, U/S 50. The Admin changes it under Master settings, or for one item or store in the Item master. It is only printed; nothing warns or stops.
- Keeper, SSAE and AEN/SAEN sign on the last page.

### 5.8 Opening stock

```mermaid
flowchart LR
  A[Enter on screen or upload Excel] --> B[Draft]
  B --> C[In-Charge / AEN approval]
  C --> D[Locked: go live]
```

Once locked, the opening balance is posted and transactions can start.

### 5.9 Administration flows

```mermaid
flowchart TD
  A[Admin] --> B[Organogram: new office, roles are made from level templates]
  A --> C[Users & roles: New user, role, office]
  C --> D[Message: do the first login]
  A --> E[Store settings: switches, issue limits, approval chains, work types]
  A --> F[Notification matrix and message wording]
  A --> G[Item master and clean-up]
  A --> H[Audit log and delivery log]
```

---

## 6. Administration (`br.admin`)

All these pages are behind **Master settings** at the end of the menu row.

| Page | Use |
|---|---|
| Organogram `/br/org` | Offices by level. **New office** (level, name, code, parent); the office card shows its roles (`SSAE-TST`, `SK-TST`) and **Assign user**. Offices are never deleted. |
| Users & roles `/br/users` | **New user** (name, mobile, e-mail, designation, office, role): a message about the first login is sent. A login needs a mobile number of the person's own. Row actions: lock login, unlock code entry (codes for a stock out), send the message again, roles. People are never deleted, only made inactive. |
| Acting persons `/br/acting` | Who acts for the SSAE, AEN, SAEN or DEN while they are away: post, person, first and last day, reason. Codes and approvals go to the acting person on these days, papers show both names. The officer one level up can do the same for the posts below. **End now** gives the post back. |
| Going live (in the office card of the organogram) | A new store is "In preparation" and moves no stock. The card lists what is missing: an SSAE with a valid mobile number, a memo number, approved opening stock. When nothing is missing, **Turn the store live**. |
| Gangs `/br/gangs` | Gangs and their members (Mate, Keyman, Wayman). |
| Item master `/br/items`, Clean-up `/br/items/cleanup` | Item codes, units, groups; groups of look-alike items to merge. The Store Keeper and Store In-Charge see the item list read only. |
| Store settings `/br/settings/store` | Enforcement switches (Store In-Charge approval, inspection on receipt; system default plus office override, per transaction type), limits (see below), approval chains, work types. Each change of a rule asks for a reason and counts for new papers only. Only the Admin can open this page. |
| Notification matrix `/br/settings/notifications` | Who gets which message: in the system, as a push on the phone, by SMS or e-mail. The top lines say whether SMS and push really work, and how many SMS went today. |
| Message wording `/br/settings/templates` | Bangla and English text of every message, with a preview. A push cannot name values, because it shows on a locked phone. |
| Delivery log `/br/settings/deliveries` | What was sent, to whom, success or failure. |
| Audit log `/admin/audit` | Who did what and when; cannot be edited. |
| Mock SMS outbox `/br/dev/sms-outbox` | Demo only: the SMS texts that a real gateway would send. |
| OTP preference `/br/otp-preference` | Each person chooses the channel of their codes (e-mail, SMS or both) within what the admin allows. |

**Limits** (Store settings > Limits): how much a mate, keyman, wayman, somebody of another post, or one named person may take per issue and per month before the AEN/SAEN has to agree.
1. Choose "Every store" or one store. A store's own limit comes before the one for every store, a person's own before that of the post, an item's before that of the category.
2. **Add limit**: for whom, item or category, the quantities. An empty box limits nothing.
3. **Copy to other SSAE/WAY** copies the limits of the posts. **Download Excel**, change the rows, **Bring in Excel**: the page first shows what would change and which rows are wrong; nothing is saved before "Save these limits".

**Memo numbers** (Store settings > Memo numbers): the official number that BR gave the store. Papers print it with an issue number at the end.
1. Find the store, press **Set number**. Leave "Every paper without its own number", or choose one kind of paper that has a number of its own.
2. Choose 18 or 22 digits and fill in each part. Choose the date it starts on and write the reason.
3. **Preview** shows how the first paper will look, or says why the number cannot be used. **Save** opens only after the preview.
4. The arrow beside a store shows its earlier and coming numbers. A number that is on no paper yet can be removed.

**Memo register** `/br/memo-register` (everybody who sees reports, for the own stores): each number that was given, with paper, date, receiver and state. Cancelled numbers stay. **Download Excel** takes the rows of the filters.

**New user flow**

```mermaid
flowchart LR
  A[New user form] --> B[Account and login made]
  B --> C[Mails: account created, role given, how to log in]
  C --> D[Person opens First login: number, code, new password]
  D --> E[Next time: number, password, code]
```

---

## 7. Resetting and loading the demo

- After a code update that adds a permission, `make seed-br` is enough: the step `later_template_codes` gives the new code to existing roles (today `br.items.view`). A role you edited by hand is left alone.
- The browser tests (`make e2e`) have a stack and a small demo of their own (Rajbari, Kushtia, Kashiani). They never change the demo described here.
- `make seed-br` loads the demo data (safe to run again). On a fresh install run `make br-setup` first (the seed also runs it). `make seed-br` works on an empty database.
- `make seed-br-reset` starts the demo over: it clears every business record of the BR organisation (stock movements, issues, receipts, requisitions, transfers, purchase requisitions, monthly returns, counts, messages, limits, the "E2E" test items) and makes the "Test Keeper …" and "Manual Test …" test people inactive. It keeps offices, people, roles, items, settings, the map and the audit log, then tells the demo story again. It refuses when `BR_DEMO_MODE` is not `true`.
- One step only: `make seed-br a="--only NAME"`.
- Fresh start of this project only (database, volumes, images; take a backup first): `docker compose --profile dev down -v --rmi local`, then `make up` and `make seed-br` (about 2 + 9 minutes). Needs about 10 GB free disk. Never `docker system prune`.
- Staff and offices from a file: `python manage.py import_employees --file staff.csv [--dry-run]` (columns `employee_no,name_bn,name_en,designation,office,gang,staff_type,mobile,email`) and `python manage.py import_offices --file x.json [--dry-run]`.

**What the story holds:** opening stock three months ago, then receipts and issues on every working day, for 45 stores (4 proposed stores stay empty). The numbers are the same after every reset.

| At | Item | Quantity today |
|---|---|---|
| Cumilla | Elastic rail clip 90 lb A (`PW-RAIL-00019`) | 1,850 (below its level of 3,000) |
| Cumilla | GFN liner 90 lb A (`PW-MISC-00048`) | 1,620 (below 2,000) |
| Cumilla | Fish plate 75 lb A (`PW-FISH-00003`) | 12 |
| Cumilla | Fish bolts 75 lb A | 460 |
| Laksam | Fish plate 75 lb A | 184 |

Open work at Cumilla after a reset: a requisition of the mate waiting for the In-Charge, one waiting to be handed out, a transfer on the road from Laksam, a purchase requisition with the AEN/SAEN and one awaiting supply, a recovery expected. Last month's return of Cumilla is not yet submitted. Nothing of the story is sent by e-mail or SMS.

**Offices:** 1 HQ (Rail Bhaban), 2 Chief Engineer zones, 10 DEN, 21 AEN/SAEN offices and 49 SSAE/WAY stores (45 live, 4 proposed); each store has a core warehouse and 205 roles are made from the level templates. Demo users have the e-mail `{username}@pway.example`; the requester has only a mobile number.

---

## 8. Demo script (12 steps)

Before the demo: `make seed-br-reset`, then `deploy/br/smoke.sh`. Open the app (`http://localhost:38080`) and Mailpit (`http://localhost:38025`); give each person of the story a private window. A person gets at most three codes in ten minutes. `make e2e` clicks the same steps on its own small demo.

| Step | Who | Clicks | Expected |
|---|---|---|---|
| 1 | `br.admin` | Organogram → **New office** (SSAE/WAY, পরীক্ষা / Test, `TST`, parent AEN/SAEN Cumilla) → Save; Users & roles → **New user** (office TST, role `SK-TST`) | "Office saved"; roles `SSAE-TST`, `SK-TST`; login message in Mailpit (offices are never deleted: use another code next time) |
| 2 | `br.admin` | Store settings → Limits (choose Cumilla) | ERC limit 500 per issue and 4,000 per month for each post; above it the AEN/SAEN decides |
| 3 | `sk.cml` | Sign in, look at the dashboard | "Waiting for me", reorder list, reminder to submit last month's return |
| 4 | `sk.cml` | **Direct stock out**: Gang 74, Abdul Karim; ERC **800** and GFN liner **350**; work type; km; recovered 300 → **Issue with OTP** | Warning that 800 is over the limit of 500; the code goes to `ssae.cml` |
| 5 | `ssae.cml`, `sk.cml`, `aen.cml` | SSAE reads the code in Mailpit, sees the issue on the phone under Quick stock out; keeper types the code → Confirm → Print; AEN Approve (clips); keeper: Issues in progress → **Issue with OTP** → new code of the SSAE → Confirm → Print | Liners go out at once, clips after the AEN; two challans `CH/SSAEWAY-CML/<year>/<no>` |
| 6 | `sk.cml`, `ssae.cml`, `aen.cml` | Returns → Recovered: challan of the clips, ERC, U/S, **285** → Receive; In-Charge Approve; AEN Approve | Current stock: 285 more ERC in S A Return, U/S (clips 1,050 in Petty) |
| 7 | Mate (phone), `ssae.cml`, `aen.cml`, `ssae.lkm`, `ssae.cml` | Mate: request fish plate **20**, fish bolt **80**; In-Charge approves 12, Ask for a transfer; AEN: Find stock → Laksam → Order; Laksam: carrier → Items ready, send the code to the SSAE → type the code of `ssae.lkm` → print challan and gate pass; Cumilla: Received | "8 short"; finder shows Laksam 184; transfer ends "Received"; the mate gets a message |
| 8 | `ssae.cml`, `aen.cml`, `den1.ctg`, `sk.cml` | Purchase requisition: ERC, **Petty Stock**, 2000, rate 120 → Save draft → Send for approval; AEN, DEN approve; keeper Stock in against it; In-Charge and AEN approve | "In approval", "Awaiting supply", then "Closed" |
| 9 | `sk.cml`, `ssae.cml` | Monthly return → last month → Mark as checked; In-Charge Submit | Draft → Checked → Locked; mail with PDF and Excel to AEN, SAEN, DEN, CE, ADG |
| 10 | `den1.ctg`, `adg.infra`, `aen.cml` | Dashboards; AEN opens a Feni document address | DEN sees its stores; HQ all; AEN gets "not found" for Feni |
| 11 | `adg.infra` | Rail map → click the track Laksam–Cumilla → click an office | Gauge, km, speed, responsible people with phone numbers; stock summary |
| 12 | anyone | **বাংলা / EN**; phone app `/m` | Every label, number and date changes |

---

## 9. Phone app

Open `/m` (start page `/m/start`) on a phone. Sign in with the mobile number and password; the code arrives by SMS (demo: mock outbox). The Mate can create a request (items, work, km), track it, see messages and return unused items. An In-Charge can also approve on the phone. The app works in Bangla and English.

### Installing the phone app on an Android phone (local stack)
Chrome offers the install only on HTTPS or on `localhost`, so the computer's network address does not work. A USB cable makes the phone's `localhost:38080` the computer's.

1. Phone: Settings > About phone, tap **Build number** seven times; then Developer options > **USB debugging** on. Connect the cable and allow the computer on the phone.
2. Computer: `adb devices` must list the phone as `device`; then `adb reverse tcp:38080 tcp:38080` (again after every reconnect).
3. Phone, in Chrome: open `http://localhost:38080/m/start` and sign in as `01730000228`. The code is on the computer: `br.admin`, Master settings > Mock SMS outbox.
4. On the phone home page: Chrome menu (three dots) > **Install app** (or **Add to Home screen** > **Install**).
5. Open **P-Way MMS** from the home screen: it opens without the address bar.
6. Afterwards: `adb reverse --remove tcp:38080`, and switch USB debugging off.

On a server with HTTPS only steps 3 to 5 are needed, with the server's address.

---

## 10. Problems and answers

| Problem | Answer |
|---|---|
| "Wrong code. N tries left" | Five wrong tries in all lock the login for 15 minutes. A code for a stock out allows 5 tries; then ask for a new one. |
| Login locked | Wait 15 minutes. |
| "Code entry is locked" at a stock out | Three unused codes in a row lock it. The admin: Users & roles → Unlock code entry. |
| No code arrives | Demo: look in Mailpit (e-mail) or the mock SMS outbox (people without an e-mail address). Real: check the Delivery log. |
| "Above the limit" | The line goes up the approval chain; the other lines go on. |
| "Not found" on a document of another office | Office scope: you only see your own office and the offices below it. |
| "Not allowed" page | Your role does not have that permission. Ask the admin. |
| "This item cannot be held in that stock category" when you save a stock in, a purchase requisition or a stock-out line | The item is not kept in the category chosen (the form starts with Imprest). Choose one of the categories the message lists, for example Petty Stock. |
| The sign-in mail is in Bangla | The default language is Bangla; the six digits are in the subject and the body. |
| A new person added to a store office asks for a Gang | Gang members have no login: leave the role empty and the person is listed as "No login". |
| A new user got two role mails | Run `make seed-br a="--only one_role_notice"` once on an install made before 2026-12-26. |
| Month is locked | The month was submitted. Re-opening needs DEN approval. |
| Rails quantity | Type feet-inches, for example `712'-0"`. |
| Printed form shows Bangla while the screen is English | By design: printed BR forms are always in Bangla. |
