# UI mockup — P-Way Material Management System (Bangladesh Railway)

**These two files are the theme.** Every screen any agent builds must look and behave like them. Do not add new colours, fonts or UI libraries unless `docs/DECISIONS.md` records why.

| File | What it shows |
|---|---|
| `theme.html` | Web app (desktop and laptop). It has a login screen, the dashboards for 6 roles, the rail map, the organogram, store operations, reports, the B.R.E/1730 monthly return, the challan, the item master, users and roles, and master settings. Open it in Chrome and use the yellow **Demo** bar to switch roles. |
| `mobile.html` | Mobile app (PWA) in phone frames. It has 6 requester screens (Mate, Keyman, Wayman) and 3 screens for the SSAE and officers. |

Both files are self-contained: fonts and map outline are embedded, so they work offline. The demo data in them is made up, and the station positions are approximate.

## Logo and emblem: action needed

The mockup loads the logo from `docs/images/br-logo.png`. If that file is missing, it shows a neutral placeholder (a green disc with a track icon). Before any demo:
1. Put the **official Bangladesh Railway logo** at `docs/images/br-logo.png` (square PNG, transparent background, at least 256 px).
2. Put the **Government of Bangladesh emblem** at `docs/images/gov-emblem.png`. The challan, monthly return and report headers have a dashed circle where it goes.
3. Get the client's permission before using either one in anything public.

## Design tokens

| Token | Value | Use |
|---|---|---|
| `--g-700` | `#006A4E` | Primary: buttons, active menu, links |
| `--g-800` / `--g-900` | `#00553D` / `#00412F` | Government top strip, page titles, mobile header |
| `--g-50` / `--g-100` | `#EEF8F3` / `#D7F0E5` | Selected rows, info panels |
| `--red-600` | `#D7263D` | Alerts, badges, below-reorder, piloted office; red end of the header stripe |
| `--gold-600` / `--gold-50` | `#C98A00` / `#FFF6DB` | Pending, draft, warning boxes |
| `--blue-600` | `#1D63D8` | Info, metre gauge (map line `#1F5FAD`) |
| `--violet-600` | `#6D3FD6` | Transfer, monitoring roles, dual gauge (map line `#7A3FD1`) |
| `--orange-600` | `#E0610F` | Direct stock out, DEN marker, broad gauge (map line `#D9480F`) |
| `--ink` / `--muted` | `#1C2430` / `#6B7584` | Text |
| `--bg` / `--card` / `--line` | `#F3F6F4` / `#FFFFFF` / `#E3E8E5` | Page, cards, borders |
| `--radius` / `--radius-sm` | `12px` / `8px` | Cards / inputs |
| Font | **Hind Siliguri** 400/500/600/700 (Bangla + Latin), fallback Noto Sans Bengali | Everything. Bundle it locally; no CDN. |
| Base size | `15px`; users can switch to 13–19 px with A- / A / A+ | Body text. Inputs and buttons are 44 px tall (48 px for the main action). |

**Stock category colours** (used the same way everywhere): Imprest `#0F766E` · S A Return `#7C3AED` · Consumable `#D97706` · Petty `#2563EB` · Relief Train `#DC2626`.

**Office status colours** (organogram and map): existing `#BFE3FA` (green pin on the map) · proposed `#F59E0B` · piloted `#D7263D`.

## Layout rules

- **Header:** a thin dark-green government strip with the date and A- / A / A+ text-size buttons. Under it, a white header with the logo, system name, global search, a **বাংলা/EN** switch, the bell, and the user chip. The header has a 3 px green-and-red stripe along its bottom edge, like the national flag.
- **Sidebar:** 252 px, white. The user's office card sits at the top. Menus are grouped (daily work, stock and reports, monitoring, administration). Each role sees only its own menu (`navFor()` in the mockup).
- **Pages** open with: breadcrumb, then title and one-line explanation, with the actions on the right. The main action is the green button.
- **Service tiles** follow land.gov.bd: a white card with a coloured top border, a large icon in a tinted square, a title and a sub-line. Field roles see them on the dashboard.
- **Forms** are numbered sections (1, 2, 3, 4), one question per section, and each has a stepper at the top. Use large radio cards instead of small radio buttons. Use live stock chips beside quantity fields. Warnings appear inline (gold), never as pop-up alerts.
- **Status** always has colour, a dot and words. Never use colour alone.
- **Tables:** sticky header, numbers right-aligned in Bangla digits when the language is Bangla, and Excel/PDF buttons in the card header.
- **Drawers** open from the right for details and edit forms, so the user never loses the page. **Modals** are only for OTP and for confirming a result.
- **Bangla first.** Every label exists in Bangla and English. Numbers, dates and BDT follow the language, with lakh/crore grouping (`৳ ৭.১৯ কোটি` / `BDT 7.19 Cr`).
- **Scope:** every dashboard, table, report and map popup shows only the SSAE/WAY offices the user's role is allowed to see. Monitoring users can narrow that further with the "Showing data of" picker.

## Screens in `theme.html` (route → purpose)

| Route | Screen | Roles |
|---|---|---|
| `#login` | Password, then OTP (SMS and email) | all |
| `#dash` | Six dashboards: HQ, DEN, AEN/SAEN, SSAE (Store In-Charge), Store Keeper, Admin. Each has pending tasks, reorder/out-of-stock, trends, value by category, most-used items and dead stock. | all |
| `#map` | Rail map: lines by gauge (double lines dashed), stations, SSAE/WAY, AEN/SAEN, DEN and HQ markers, colouring by jurisdiction, search. Clicking a track, station or office shows its details and the users who hold the roles. Admins can edit details and attachments. | per role permission |
| `#org` | Organogram in level bands like the BR chart. Clicking an office shows its roles (`SSAE-CML`, `SK-CML`, `AEN-CML`…), the users in them and their access. Admins can add or edit offices. | all view, admin edits |
| `#out` | Direct stock out: receiver → items → work (section, line, km, work type) → check and issue with OTP. Shows issue-limit escalation and the recovered-material flag. | SSAE, SK |
| `#in` | Stock in from PR, project/contract (S A Return source), recovered material or direct; unit rate and value; attachments | SSAE, SK |
| `#reqs` / `#approvals` | Requisition inbox with partial approval and timeline / approvals for monitoring roles | store / monitoring |
| `#transfer` | Store-to-store workflow, the "where is it in stock" finder, the transfer order with carrier and optional inspection | all |
| `#returns`, `#pr`, `#audit` | Return / recovered / damage, purchase requisition (SSAE → AEN/SAEN → DEN), physical audit | |
| `#stock`, `#opening` | Current stock in 6 buckets; opening stock entered on screen or from Excel | |
| `#monthly` | B.R.E/1730 monthly return: draft, submit, lock, auto-send. Monitoring roles see each office's submission status. | |
| `#challan` | Bangla government challan (number, recipient, quantity in figures and words, order text, 3 signatures, QR code) | |
| `#reports` | 20+ reports grouped by type, plus scheduled email reports | |
| `#items`, `#users`, `#settings` | Item master, users and roles (mini HRM), master settings (In-Charge and inspection enforcement, issue limits, approval chains, return dates, notification matrix, OTP, number series) | admin |

## Mobile (`mobile.html`)

Phone width is 360 px. The header and the bottom navigation bar (Home, Requests, Alerts, Profile) are dark green. Use one large main button per screen. Choices are chips and +/− steppers instead of typing. Request progress looks like parcel tracking. Sign-in is by mobile number and an SMS code, with no password. Build it as an installable PWA from the same React code (see `docs/DECISIONS.md`); a Flutter app can come later.

## For agents

- Copy the tokens above into `frontend/src/theme/` and build Ant Design components on them.
- Use the screen structure and Bangla wording from the mockup as the default text in `i18n/bn`. Do not invent new labels when the mockup already has one.
- The mockup draws its own charts and map in SVG so it can be one file. The real app uses the chart and map libraries recorded in `docs/DECISIONS.md`, styled to match.
