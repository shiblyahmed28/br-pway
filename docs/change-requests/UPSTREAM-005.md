# UPSTREAM-005: A public call to mark one requisition issue as collected

| Field | Value |
|-------|-------|
| Requested by | BR build (4.5, review 4 S1, audit 4) |
| Date | 2026-12-23 |
| Status | approved by the owner (2026-12-24, D-BR-048 (22)); to be made in the Smart Inventory repo, see UPSTREAM-BUNDLE.md |
| Target | Smart Inventory, then `git merge upstream/master` here |

## Why BR cannot do it alone
BR hands a requisition out in one or more issues, each with its own challan, and the requester collects with a one-time code. Core's `fulfilment._confirm(actor, requisition, method, attachment)` marks the whole requisition collected.

## Workaround today
`apps/br_store/services_req.py` checks the code itself and then calls the private `_confirm`. One code therefore marks every issue of the requisition collected, not only the chosen one.

## Requested
A public `fulfilment.confirm_issue(actor, requisition, issue_id, method, attachment=None)` that confirms one issue and moves the requisition to COLLECTED only when every issue is collected. BR then removes the private call.

