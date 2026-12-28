# UPSTREAM-010: start a requisition that needs no approval step

| Field | Value |
|-------|-------|
| Requested by | D-BR-088 (Chrome walk 6) |
| Date | 2026-12-25 |
| Status | done (Smart Inventory CR-109, merged 2026-12-25) |
| Target version | next Smart Inventory release |

## Need
The Store In-Charge's own entry counts as the In-Charge approval. Damage, opening stock, stock in, direct issue and transfer dispatch already skip that step. A requisition the In-Charge writes for a person has only that step, and core's requisition service always starts the approval engine, which needs at least one person other than the requester. The requisition is refused.

## Change in Smart Inventory
Let the caller of the requisition submit service say that the document is approved by its writer (for example `submit(..., pre_approved=True)`), only from server code and never from the API body. The requisition goes to APPROVED with the asked quantities as approved quantities, `on_approved` runs, and the audit log records that the step was skipped and by whom.

## Result
Built as written; BR uses it in `services_req.submit` (D-BR-094).
