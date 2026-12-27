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

## Layout rules
- Top bar, yellow stripe, then one row of menu words. No sidebar, no icon tiles.
- List on the left, the chosen paper on the right. The paper looks like the real BR paper.
- White sheets with thin lines. No shadows, no gradients, no rounded cards, no coloured top borders on cards.
- One yellow button per page. Reject and send back are red outline.
- State is a coloured dot with words. Never colour alone.
- The store home starts with the line diagram of the store's own section, then what needs a decision.
- Bangla digits in Bangla, English digits in English. Each label exists in both languages.

## Photos
Locomotive 6519 by A S M Jobaer and the freight train at Alishwar by Sobuz Khan (both CC BY-SA 4.0), Kamalapur yard by S.M.M.Musabbir Uddin (CC BY 4.0), from Wikimedia Commons, cropped and slightly toned. Keep the credit line in the footer. Replace them with BR's own photos when BR sends some.
