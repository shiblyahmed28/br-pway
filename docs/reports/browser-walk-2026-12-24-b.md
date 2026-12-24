# Browser walk 5 (2026-12-24, Chrome, local demo stack http://localhost:38080)

Signed in for real as the demo users `br.admin` and `sk.cml` (codes from local Mailpit). Screens in `docs/reports/screens/walk5-*.jpg`.

| Screen | Result | Screenshot |
|---|---|---|
| Notification matrix with the new "Add post row" bar | loads, 4 channels, toggles | walk5-matrix |
| Message wording and live preview (SMS, Bangla, 65 chars, 1 part) | OK | walk5-wording |
| Delivery log | rows with status, filters | walk5-deliveries |
| Mock SMS outbox | rows, Bangla text | walk5-sms-outbox |
| Mailpit inbox | codes and report mails | walk5-mailpit |
| Item master, "Excel (BR)" panel (template, check-only switch, upload) | OK (file picker not driven) | walk5-item-excel |
| Users and roles, Roles tab, "All offices" | 206 roles with an Office column | walk5-roles-all |
| Item clean-up (empty state) | OK (upload needs a file) | walk5-cleanup |
| Opening stock | full item list, per-pool rows | walk5-opening-stock |
| Current stock | six states, filters | walk5-current-stock |
| Monthly return list | per store, status | walk5-monthly-return |
| Reports (groups Stock, Transactions, ...) | OK | walk5-reports |
| Rail map | lines, stations, offices; base-map notice (no `bangladesh.pmtiles`) | walk5-rail-map |
| Organogram | tree with proposed and flagged offices | walk5-organogram |
| User menu: My messages / Sign out | OK | walk5-user-menu |
| My messages as the keeper `sk.cml` (in-app, SMS and e-mail rows with status) | OK | walk5-my-messages-keeper |

Sign-in with a Mailpit code worked for both users. Not checked by eye: 360 px layouts (the resize tool does not change the viewport), file pickers and downloads (need your OK), comparison of printed forms with the paper originals (a person), the real OSM and PMTiles files (internet download).
