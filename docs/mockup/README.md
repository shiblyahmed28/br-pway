# Mockup and theme: BR P-Way MMS

**`theme.html` is the theme.** Open it in Chrome. The yellow button "সব স্ক্রিন" at the top right lists every screen, and the role list in the blue bar switches the person. It holds the public home page, all web screens, the DG, ADG and CE dashboards and the mobile app screens.

Build every screen to match it: same layout, same order, same Bangla words. The black strip at the top belongs to the mockup only. All people, quantities, limits, notices, speeds and kilometres in it are samples: never copy them into code.

## Tokens
Colours come from the paint of Bangladesh Railway locomotive 6519. **There is no green in the interface**, except inside the official emblem.

| Token | Value | Use |
|---|---|---|
| `--loco` | `#0F3B5C` | Top bar, primary buttons, table header line |
| `--loco-d` | `#0A2A43` | Top strip, footer, hover |
| `--rail` | `#1C6796` | Links, bars, "good" state |
| `--yel` | `#E3A32B` | The one main action on a page, stripe under the top bar, warning |
| `--red` | `#B5341C` | Problem, reject, needs action |
| `--ink` / `--mut` | `#17212A` / `#54616C` | Text / secondary text |
| `--ln` / `--ln2` | `#CBD2D8` / `#E3E7EA` | Borders / row lines |
| `--bg` / `--tint` | `#EFF1F3` / `#E8F0F5` | Page / selected row |
| Corner radius | `2px` | Buttons and inputs. Sheets have square corners |
| Font | Noto Sans Bengali variable (weight and width) | Everything. Headings are bold and narrow (`font-stretch: 72% to 80%`). Bundle it (`@fontsource-variable/noto-sans-bengali`), no CDN |
| Body size | `15px`, inputs and buttons `42px` high | |

Chart colours: `docs/KPI.md`. Map line colours: broad gauge `#B5341C`, metre gauge `#26323B`, dual gauge `#1C6796`, double line drawn as two rails.

The values live in `frontend/src/theme/br/tokens.ts`; `ThemeProvider` sets them on the document as the CSS variables of the same names. Tests hold every text and background pair at 4.5:1 or more and refuse any green value in `frontend/src`.

More colours the mockup uses inside its parts, named in the same file: `--amber` `#8A5A00` (yellow as text), `--head` (table heads), `--field` (border of inputs), `--hover`, `--track` (back of a bar), `--on-loco` (second text on the blue bar), `--warn-bg`/`--warn-ink`, `--bad-bg`/`--bad-ink`.

## Shared parts
All of them are on the page `/dev/ui`, which opens only while the server is in debug mode. Use them, do not draw them again.

| Part | Code | In the mockup |
|---|---|---|
| Page title with actions | `components/PageHead` | `.ttl` |
| Sheet, list with the paper beside it | `components/ui/parts`: `Sheet`, `Register` | `.sheet`, `.split` |
| State dot, warning line | `StateDot`, `Notice` | `.lamp`, `.warn/.bad/.good` |
| Names and values, bar, steps of a paper | `KeyValue`, `Bar`, `StepTrack` | `.kv`, `.bar`, `.steps` |
| Quantity stepper, code boxes | `QtyStepper`, `OtpBox` | `.q`, `.otp` |
| KPI tiles | `KpiRow`, `KpiTile` | `.kpis` |
| Line chart, paired bars | `components/ui/Chart` (ECharts) | `lines`, `bars2` |
| Paper with signatures | `PaperFrame` | `.paper`, `.sig` |
| Loading, empty, error | `components/states` | none |
| Date or month in the language of the screen | `components/ui/DateField` | `.f` |
| Quantity with its unit | `components/ui/Qty` | none |
| Table, tabs, select, dialog, buttons | Ant Design with `theme/br/antdTheme.ts`. The one yellow button: `className="br-main-action"` | `table`, `.tabs`, `.btn` |

## Layout rules
- Top bar, yellow stripe, then one row of menu words. No sidebar, no icon tiles. Pages the mockup has no word for stand behind "আরও" and "মাস্টার সেটিংস" at the end of the row; text size, language and sign-out stand behind the name.
- List on the left, the chosen paper on the right. The paper looks like the real BR paper.
- White sheets with thin lines. No shadows, no gradients, no rounded cards, no coloured top borders on cards.
- One yellow button per page. Reject and send back are red outline.
- State is a coloured dot with words. Never colour alone.
- The store home starts with the line diagram of the store's own section, then what needs a decision.
- Bangla digits in Bangla, English digits in English. Each label exists in both languages.

## Photos
Locomotive 6519 by A S M Jobaer and the freight train at Alishwar by Sobuz Khan (both CC BY-SA 4.0), Kamalapur yard by S.M.M.Musabbir Uddin (CC BY 4.0), from Wikimedia Commons, cropped and slightly toned. Keep the credit line in the footer. Replace them with BR's own photos when BR sends some.
