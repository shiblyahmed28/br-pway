"""br_transfer permission codes (docs/modules/br_transfer.md)."""

from core.rbac.registry import PermissionDef, register

register(
    "br_transfer",
    PermissionDef("br.transfer.view", "View transfers (read only)", "স্থানান্তর দেখা (শুধু পড়া)"),
    PermissionDef("br.transfer.request", "Request a store-to-store transfer", "স্টোর-থেকে-স্টোর স্থানান্তরের অনুরোধ"),
    PermissionDef("br.transfer.order", "Issue a transfer order", "স্থানান্তর আদেশ দেওয়া"),
    PermissionDef("br.transfer.dispatch", "Dispatch a transfer", "স্থানান্তর প্রেরণ"),
    PermissionDef("br.transfer.receive", "Receive a transfer", "স্থানান্তর গ্রহণ"),
    PermissionDef("br.transfer.inspect", "Inspect a received transfer", "গৃহীত স্থানান্তর পরিদর্শন"),
    PermissionDef("br.transfer.inspect_approve", "Approve an inspection report", "পরিদর্শন প্রতিবেদন অনুমোদন"),
)
