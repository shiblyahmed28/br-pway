# CR-109: send a requisition its writer may approve (BR UPSTREAM-010)

Status: done (2026-12-25). Generic; Smart Inventory behaves as before when no edition uses it.

## Need
In an edition the person who writes a requisition can be the only approver of its only step. The engine never lets people approve their own document, so such a requisition could not be sent at all.

## What it adds
`requisitions.submit(actor, organization, pk, if_match, pre_approved=True)`: all checks of a normal submit run (state, active items, entitlements), no approval is started, the asked quantities become the approved ones, stock is held as after an approval and `requisition.approved` is announced. The audit log has `workflow.requisition.approval_skipped` next to `submitted` and `approved`.

The option exists only for server code. The API does not read it from the body. The edition must check first that the writer is the approver.

Test: `apps/inventory/tests/test_requisitions.py::test_an_edition_may_send_a_requisition_its_writer_approves`.
