"""Where a message leads (Chrome walk 6): the page of the record an event is about. A caller may still pass its own
`link` in the context; without this map the messages led nowhere."""

from __future__ import annotations

# The page of each record. `{id}` only where the page opens one record by id.
PAGES = {
    "br_transfer.order": "/br/transfer/{id}",
    "br_transfer.request": "/br/transfer",
    "br_purchase.pr": "/br/pr/{id}",
    "br_store.directout": "/br/out",
    "br_store.dailyout": "/br/reports",
    "br_store.stockin": "/br/in/list",
    "br_store.damage": "/br/returns",
    "br_store.audit": "/br/audit",
    "br_items.openingsession": "/br/opening",
    "br_reports.return": "/br/monthly",
    "workflow.requisition": "/br/requisitions",
    "item": "/br/stock",
}
# Answered in the approvals inbox, which opens the document from its id.
ANSWERED = frozenset(
    {"br_transfer.order", "br_purchase.pr", "br_store.directout", "br_store.stockin", "br_store.damage",
     "br_store.audit", "br_items.openingsession", "workflow.approval"}
)  # fmt: skip


def link_for(ref: tuple[str, str] | None, kind: str) -> str:
    """`kind` is the recipient kind: an approver is taken to the question, everybody else to the record."""
    if ref is None:
        return ""
    if kind == "APPROVER" and ref[0] in ANSWERED:
        return f"/br/approvals?id={ref[1]}"
    return PAGES.get(ref[0], "").format(id=ref[1])
