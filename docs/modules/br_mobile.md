# Module: Mobile app (PWA)

Backend app: `backend/apps/(no backend app; mobile endpoints live in each module under /br/m/)/` · Frontend: `frontend/src/features/br-mobile/` · Built in: Phase 9 · Status: see TODO.md

## Purpose
An installable mobile web app under `/m/`. Requesters (Mate, Keyman, Wayman) ask for items, track requests like a parcel, return unused items and get alerts. The SSAE approves and does quick stock outs. Officers see a mini dashboard. Layout follows `docs/mockup/mobile.html`.

## Users and permissions
| Permission / role | Can |
|---|---|
| requester (role type END_USER, dashboard MOBILE) | own requests only |
| SSAE / SK | office queue |
| monitoring roles | mini dashboard (scoped) |

## Entities
None new. Uses Employee (gang), Requisition (core workflow + BR info), OTP. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
flowchart LR
  S[Sign in: mobile + password, OTP gate] --> H[Home: ready items first, tiles]
  H --> N[New request: pick items +/-] --> W[Work details: chips, km, collector] --> R[Request sent]
  R --> T[Tracking: sent → approved → ready → collected]
```

## Business rules
1. A requester sees only items enabled for their office, with stock shown as In stock / Low / Out (never exact quantities, unless `br.mobile.show_qty`).
2. A request becomes a core requisition with BR info (gang, work type, line, km, collector).
3. "Collected" is confirmed by the store with an OTP (purpose `REQ_COLLECT`).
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
| `br.req.ready` | requester (SMS + in-app) |

## Open points
- none
