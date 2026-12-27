# KPIs and trends for DG, ADG and CE

Screens: `docs/mockup/theme.html` (top bar button "সব স্ক্রিন", then the DG, ADG or CE dashboard). Rules: `docs/WORKFLOW.md`, "Top management dashboards".

Targets below are starting values, not BR policy. The Admin can change each one in master settings.

## How every KPI works
- Calculated per store and month first, then added or averaged upward. DG, ADG, CE and DEN therefore always see figures that agree.
- A month is a Dhaka calendar month, by the **real date** of the paper, not the entry date.
- "This month" on the page is the last finished month. The arrow compares it with the month before.
- A store that is not live is left out and counted in a line "N stores not started".
- No data means the words "তথ্য নেই", never a zero.
- The office scope is applied on the server.

## The eight KPIs
| Key | Bangla name | Formula | Good direction | Target | Yellow | Red |
|---|---|---|---|---|---|---|
| `stock_value` | মজুদের মূল্য | Sum of quantity × average rate × condition factor, month end | none | none | | |
| `critical_available` | জরুরি মাল হাতে আছে | Critical item lines at or above their reorder level ÷ all critical item lines, month end | up | 90% | below 85% | below 75% |
| `returns_on_time` | সময়মতো মাসিক রিটার্ন | Stores that submitted B.R.E/1730 by the due day ÷ live stores | up | 100% | below 85% | below 75% |
| `stores_at_risk` | ঝুঁকিতে থাকা স্টোর | Number of stores whose `critical_available` is below 75% | down | 0 | 1 or more | none |
| `approval_days` | অনুমোদনে গড় সময় | Mean time from "sent for approval" to the decision, all steps decided in the month | down | 1 day | above 2.0 | above 2.5 |
| `supply_days` | চাহিদা থেকে মাল পেতে | Mean time from requisition sent to stock issued, requisitions issued in the month | down | 3 days | above 4.5 | above 5.5 |
| `recovery_rate` | পুরোনো মাল ফেরত এসেছে | Recovered quantity ÷ quantity marked "recovery due", for issues made in the month | up | 80% | below 72% | below 62% |
| `dead_stock_value` | অচল মজুদ | Value of item lines with no issue or transfer out in the last 12 months | down | none | | |

Compare the **displayed** (rounded) value with the warning level, so two cells that both read 72% never have different colours.

A critical item is one the Admin has marked. While none is marked, every item with a reorder level counts.

## Trends and tables
| Tab | Content | Form |
|---|---|---|
| Summary | Received and issued value per month | Paired bars |
| Summary | `critical_available` per month: West and East, or the chosen DEN, with the target line | Lines |
| Summary | Needs attention: returns not submitted, stores at risk, purchase requisitions waiting over 90 days | List with buttons. A row with nothing to report is hidden |
| Summary | Store condition | Map: 85% and above blue circle, 75 to 84% yellow circle, below 75% red square |
| Stock and supply | Months of stock left per critical item: stock ÷ average monthly issue of the last 6 months. Mark at 3 months | Bars, red below 2, yellow below 3 |
| Stock and supply | Items low or out, by number of stores, and how many are in a purchase requisition | Table |
| Stock and supply | Purchase requisitions by step and age: up to 30, 31 to 90, over 90 days, with value in lakh | Table |
| Speed of work | `approval_days`, `supply_days`, `recovery_rate` per month with target line | Lines |
| Speed of work | `returns_on_time` by DEN and month, last 6 months | Colour table |
| Comparison | All KPIs by DEN, or by store when a DEN is chosen. On-time returns are averaged over the chosen period | Table with yellow and red cells |

## Chart rules
- Colours: West `#1C6796`, East `#C98A14`, received `#1B5A8E`, issued `#4C9FD1`. Yellow `#E3A32B` and red `#B5341C` only mean warning.
- One scale per chart, never two. Each line is named at its end. Each chart has a "টেবিল দেখুন" switch.
- Hover or touch shows the month and exact values. Print and PDF show the same page without filters and buttons.

## Where the data comes from today
`br_dash.DailySnapshot` already keeps value, below-reorder count, out-of-stock count, receipts and issues per store and day (`backend/apps/br_dash/services.py`). Returns come from `br_reports.MonthlyReturn`, approvals from core `workflow` approval instances, requisitions from `br_store.BrReqInfo`, recovery from `br_store.RecoveryLink`, dead stock from the `dead_stock` report in `br_reports`. Step 17.1 adds one monthly table, so the page does not scan the ledger.
