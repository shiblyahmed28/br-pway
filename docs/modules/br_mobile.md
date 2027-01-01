# Module: Mobile app (PWA)

Backend app: `backend/apps/(no backend app; mobile endpoints live in each module under /br/m/)/` · Frontend: `frontend/src/features/br-mobile/` · Built in: Phase 9 · Status: see TODO.md

## Purpose
An installable mobile web app under `/m/`. Requesters (Mate, Keyman, Wayman) ask for items, track requests like a parcel, return unused items and get alerts. The SSAE approves and does quick stock outs. Officers see a mini dashboard. Layout follows `docs/mockup/theme.html`.

## Users and permissions
| Permission / role | Can |
|---|---|
| requester (role type END_USER, dashboard MOBILE) | own requests only |
| SSAE / SK | office queue |
| monitoring roles | mini dashboard (scoped) |

## Entities
`PushDevice` (br_comms). Returns are the `BrReturn` of br_store (13.7). Otherwise Employee (gang), Requisition (core workflow + BR info) and OTP. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
flowchart LR
  S[Sign in: mobile + password, OTP gate] --> H[Home: ready items first, tiles]
  H --> N[New request: pick items +/-] --> W[Work details: chips, km, collector] --> R[Request sent]
  R --> T[Tracking: sent → SSAE → AEN/SAEN if above the limit → ready → issued]
```

## Business rules
1. A requester sees only items enabled for their office, with stock shown as In stock / Low / Out (never exact quantities, unless `br.mobile.show_qty`).
2. A request becomes a core requisition with BR info (gang, work type, line, km, collector).
3. The items leave the store with the code of the SSAE (13.4). Each step of the tracking page shows date, person and reason; the server writes the steps.
4. Large touch targets (≥48 px), Bangla first, works on Android 9 Chrome, installable manifest, works on a slow network (no heavy charts on the requester side).

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Requester: sign in, home, pick items, work details, tracking, my requests | /m/... | mobile.html screens 1–6 | /br/m/* |
| SSAE home, approve; AEN/SAEN dashboard | /m/... | mobile.html screens 7–9 | /br/m/* |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.mobile.show_qty` | false |  |

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.req.ready` | requester (bell, push, SMS without the app) |
| `br.req.return_requested` | who answers it: the SSAE, or the AEN/SAEN (in-app) |
| `br.req.return_accepted`, `br.req.return_refused` | requester |

## Built in phase 9
- Shell: `layouts/br/MobileShell.tsx`, shown by `BrShell` for every path under `/m`; screens in `features/br-mobile/`; strings in `i18n/{bn,en}/br-mobile.json`.
- Home by role (`homeOf.ts`): MOBILE gets the requester home, INCHARGE and KEEPER the store home, everybody else the officer home.
- Routes: `/m`, `/m/start` (public), `/m/new`, `/m/requests[/<id>]`, `/m/return`, `/m/stock`, `/m/out`, `/m/approvals`, `/m/approve/<id>`, `/m/alerts`, `/m/profile`.
- Quick stock out uses the services of 4.3: receiver and work, items, then the code.
- Install: `usePhoneApp` swaps in `/br/manifest.json` and BR's icons while a phone page is open.
- Decisions: D-BR-095.

- 13.7: `/m/return` lists what the person asked to return with its answer; one that was sent back is corrected or taken back there. The store no longer takes a return in on its phone home: the SSAE answers it under Approvals.
- Audit of phase 9 (D-BR-098): one-step sending with a key, a sent-back request is corrected at `/m/requests/<id>/edit`, messages open their request, open issues are handed over from the first step of quick stock out, the store home shows the monthly return reminder and the officer home a six-month chart.

## Open points
- The app language is not passed to the sign-in page.
- Push messages come with Firebase: the server side in 14.5, the app in 18.2. These web pages do not get them.
- The Flutter app replaces these pages in 18.8.
