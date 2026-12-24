# Browser walk, 24 Dec 2026 (local stack, Chrome, demo users)

Sign-in with real Keycloak plus the e-mailed code (read from local Mailpit) worked for `br.admin`, `sk.cml`, `ssae.cml` and `den1.ctg`.

| # | Flow | Result | Screenshot |
|---|---|---|---|
| 1 | Admin: organogram, item master, notification matrix, delivery log, store settings load | PASS | `screens/org-chart.jpg`, `item-master.jpg`, `notify-matrix.jpg`, `delivery-log.jpg`, `store-settings.jpg` |
| 2 | Keeper (`sk.cml`): dashboard, then Direct stock out (gang 74, Abdul Karim, 5 of PW-FAST-00003, routine maintenance, OTP from Mailpit) gives challan CH-2026-000002; current stock fell 40 to 35 | PASS | `keeper-dashboard.jpg`, `direct-out-challan.jpg` |
| 3 | Keeper marks the Cumilla 2026-11 return checked; In-Charge (`ssae.cml`) submits it (month locks, mail recipients listed) | PASS | `monthly-return-locked.jpg` |
| 4 | In-Charge asks to re-open (reason); DEN (`den1.ctg`) sees it in Approvals and on the page, approves with the new in-page button; return goes back to Draft | PASS | `monthly-return-reopened.jpg` |
| 5 | DEN dashboard: six stores, "Last 6 months" column draws | PASS (lines are flat) | `den-dashboard-stores.jpg` |

## Findings
- Demo items carry no prices, so every stock value and every sparkline is 0. The seed needs unit prices for a meaningful demo (data gap, not a code bug).
- Gang 76 (Cumilla - Mainamati) has no members in the demo data, so the person list is empty for it; gang 74 works.
- The first click on "Ask to re-open" only focused the button on one try; the second opened the box (not reproduced, watch for it).
- The monthly list ignores a `?status=` address parameter (filters work from the page controls).
