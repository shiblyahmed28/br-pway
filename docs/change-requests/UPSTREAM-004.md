# UPSTREAM-004: A public service to write approval steps for a document type

| Field | Value |
|-------|-------|
| Requested by | BR build (3.4, 4.2, review 3 S5) |
| Date | 2026-12-23 |
| Status | approved by the owner (2026-12-24, D-BR-048 (22)); to be made in the Smart Inventory repo, see UPSTREAM-BUNDLE.md |
| Target | Smart Inventory, then `git merge upstream/master` here |

## Why BR cannot do it alone
BR's opening stock and store documents need a chain of approval steps that comes from master settings (for example sub-division, then division). Core's engine reads steps from a workflow design, and the only writer is the private `design._write_steps`.

## Workaround today
`apps/br_items/services_opening.py` and `apps/br_store/chains.py` call `design._write_steps(organization, workflow, steps)`. It writes no workflow audit entry and, on each submit, overwrites steps an administrator edited in the designer.

## Requested
A public function in `apps/workflow/services/design.py`, for example `set_steps(actor, organization, kind_code, steps, *, source)`, that: (1) writes an audit entry, (2) skips a kind whose steps an administrator marked as customised, (3) is idempotent. BR then replaces the private call in the two modules.

