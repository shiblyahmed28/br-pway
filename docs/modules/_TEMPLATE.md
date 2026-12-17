# Module: <Name>

Backend app: `backend/apps/<module>/` · Frontend: `frontend/src/features/<module>/` · Status: see TODO.md

## Purpose
<What this module does, in 2–3 lines.>

## Users and permissions
| Role | Can |
|------|-----|

## Entities
<Main models. Full columns are in DATABASE.md.>

## Workflow
```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Submitted
  Submitted --> Approved
  Submitted --> Rejected
```

## Business rules
1. <rule> (implemented in `services.py::<function>`)

## Screens
| Screen | Route | Mockup | API used |
|--------|-------|--------|----------|

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---------|-----------|------|--------------|

## Open points
-
