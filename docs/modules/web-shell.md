# Web shell and shared parts

The frame of every web page and the parts all pages are built from. Look: `docs/mockup/theme.html`, tokens and parts: `docs/mockup/README.md`. Decision: D-BR-144.

## Where things are
| What | Code |
|---|---|
| Colours, text pairs, sizes, colours of office levels and map | `frontend/src/theme/br/tokens.ts` |
| Ant Design made to look like the mockup | `frontend/src/theme/br/antdTheme.ts` |
| Blue bar, office, messages | `layouts/br/BrShell.tsx`, `BellDrawer.tsx` |
| Row of words, "More", "Master settings" | `layouts/br/MenuRow.tsx`, the entries in `menu.ts` |
| Text size, language, own pages, sign out | `layouts/br/PersonMenu.tsx` |
| Shared parts, all on `/dev/ui` | `components/ui/`, page `features/br-dev/` |

## Rules
- A new page gets an entry in `menu.ts`: group `row` only for a word of the mockup, else `more`, `admin` or `person`.
- A colour is added in `tokens.ts` only. Tests refuse green, colour values elsewhere, and text below 4.5:1. Colours of the server (`band_color`, `node_color` of an office level) are not used.
- Text size changes `--fs` and the Ant Design token together. Nothing is sized in fixed px that holds text.
- A date is `DateField`, a quantity with a unit is `Qty`, a table row that opens something uses `openRow` so that the keyboard can open it too.
- `/dev/ui` opens only while `/br/config/` says `debug: true`.

## Differences from the mockup
Compared on 1 January 2027 at 1366 and 1833 px wide.

| Difference | Why |
|---|---|
| The black strip "সব স্ক্রিন" is missing | It belongs to the mockup, not to the system |
| The name of the person with a menu instead of a list of roles and "লগআউট" | The prompt of 15.1 asks for it; the list of roles was for trying the mockup |
| "অনুমোদন", "আরও" and "মাস্টার সেটিংস" in the row | Pages the mockup has no word for (D-BR-144) |
| A calendar and a list with the sign of Ant Design instead of those of the browser | Those of the browser cannot speak Bangla on an English computer (CO-221) |
| Steps that are still to come are grey | In the mockup all steps of the sample month are done |
| A state dot under the figure of a tile on `/dev/ui` | The change against last month comes with the dashboards (15.2 and later) |
| The pages themselves still have their old build (icons on the home page, lists in boxes) | Each is built anew in its own step, 15.2 to 15.9 |
