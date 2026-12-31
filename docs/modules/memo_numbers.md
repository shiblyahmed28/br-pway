# Module: Memo numbers

Backend: `backend/apps/br_store/` (`services_memo.py`, `selectors_memo.py`, `views_memo.py`) · Frontend: `frontend/src/features/br-store/` (`MemoSection.tsx`, `MemoRegisterPage.tsx`) · Status: see TODO.md

## Purpose
Every official paper carries the memo number of its store and an issue number: `৫৪.০১.০০০০.২০৭.৫৩.০০৩.২৩.১`. The Admin sets the number of each store. The system gives the issue number and keeps a register of all of them.

## Users and permissions
| Role | Can |
|------|-----|
| Admin (`br.settings.manage`, whole railway) | Set a number, take back one that was never used |
| Everybody with `br.reports.view` | Read the register of the stores under their own office, open the paper, download Excel |

## Entities
Columns are in `docs/DATABASE.md`.
- `MemoFile`: one file number. It belongs to one store, for good once a paper carries it.
- `MemoAssignment`: from which date a store uses which file number, for all papers (`MAIN`) or for one kind (`CHALLAN`, `GATE_PASS`, `TRANSFER_ORDER`, `MONTHLY_RETURN`).
- `MemoCounter`: the last issue number of a file in a year.
- `MemoEntry`: one line of the register.

## Formats
| Digits | Parts |
|---|---|
| 18 | ministry 2, department 2, area 4, office 3, subject 2, file serial 3, year opened 2 |
| 22 | ministry 2, department 2, area 4, office 3, branch 3, subject 2, file serial 4, year opened 2 |

## When a paper gets its number
| Paper | Given | Cancelled |
|---|---|---|
| Challan | when the stock out or dispatch is posted | when that stock out is reversed |
| Gate pass | with the challan of a dispatch, if gate passes are on | not cancelled |
| Transfer order | when the officer orders, under the number of the sending store | when the order is cancelled |
| Monthly return | when the SSAE submits | when the DEN re-opens the month; the next submit takes a new number |

A move between stock categories is none of these papers. It keeps the series `br.challan`.

## Business rules
1. Every part has its exact number of digits; Bangla digits are accepted (`services_memo.compose`).
2. A file number never belongs to two stores, also not an old one (`_checked`, and the database: `uniq_br_memo_file`).
3. A change starts today or later. Papers keep their number as text (`save_number`).
4. A kind of paper uses its own number, else the main one (`selectors_memo.in_force`).
5. The number is given in the transaction that writes the paper, with the file number locked until it ends: no hole after a rollback, no number twice (`give`). It is taken before the stock rows are locked, so two papers never wait for each other.
6. Kinds that use the same file number share its counter.
7. The counter starts at 1 on 1 January in Dhaka, by the day the number is given, also for a late entry. The same number therefore comes back each year; number and year together are unique (D-BR-138). The QR code of a paper holds the year.
8. A cancelled number stays in the register and is not given again (`cancel`).
9. A store without a number for every kind of paper cannot go live (`golive.register_check`, `is_set`). Without one no numbered paper is written: 422 `no_memo_number`.
10. A number that no paper carries can be taken back, but not the last one of a live store (`remove_number`).
11. Setting and taking back need a reason. Both, and each cancelled number, are in the audit log (`br_store.memo.*`).

## Screens
| Screen | Route | Mockup | API used |
|--------|-------|--------|----------|
| Memo numbers | `/br/settings/store#s-num` | মাস্টার সেটিংস, স্মারক নম্বর | `/br/store-settings/memo/` |
| Memo register | `/br/memo-register` | none; a plain table like the other lists | `/br/memo-register/` |

## Demo
`seed_br_demo` gives each store one 18-digit number. Tongi has the number of its real challan; the office part of the others is made up (101, 102, ...).

## Open points
- BR has to say which format its stores use, and the number of each store (`TODO.md`, "Waiting for Bangladesh Railway").

## Gate pass (14.2)
A gate pass goes with its challan and carries the same number. It takes a number of its own, with its own line in the register, only when the Admin set a number for the kind "gate pass" of that store.
