"""br_store permission codes (docs/modules/br_store.md)."""

from core.rbac.registry import PermissionDef, register

register(
    "br_store",
    PermissionDef(
        "br.store.issue", "Direct stock out and issue against requisitions", "সরাসরি স্টক আউট ও চাহিদাপত্রে ইস্যু"
    ),
    PermissionDef("br.store.receive", "Stock in, returns and recovered material", "স্টক ইন, ফেরত ও উদ্ধারকৃত মালামাল"),
    PermissionDef("br.store.approve", "Store In-Charge approvals", "স্টোর ইনচার্জের অনুমোদন"),
    PermissionDef("br.stock_in.approve", "Approve stock in", "স্টক ইন অনুমোদন"),
    PermissionDef("br.pool_move.approve", "Approve moves between categories", "ক্যাটাগরি স্থানান্তর অনুমোদন"),
    PermissionDef("br.reversal.ask", "Ask for the reversal of a posted paper", "সম্পন্ন কাগজ রিভার্সের অনুরোধ"),
    PermissionDef("br.reversal.approve", "Approve reversals", "রিভার্সাল অনুমোদন"),
    PermissionDef("br.issue.approve", "Approve over-limit issues", "সীমা অতিক্রম করা ইস্যুর অনুমোদন"),
    PermissionDef("br.damage.approve", "Approve damage write-offs", "ক্ষতি বাতিলের অনুমোদন"),
    PermissionDef("br.store.damage", "Create damage write-offs", "ক্ষতি বাতিল তৈরি"),
    PermissionDef("br.store.pool_move", "Move stock between categories", "স্টক ক্যাটাগরি স্থানান্তর"),
    PermissionDef("br.audit.run", "Count stock and send audits for approval", "মজুদ যাচাই ও অনুমোদনে পাঠানো"),
    PermissionDef("br.audit.approve", "Approve audit adjustments", "যাচাই সমন্বয়ের অনুমোদন"),
    PermissionDef("br.settings.manage", "Manage store settings", "স্টোর সেটিংস ব্যবস্থাপনা", sensitive=True),
    PermissionDef("br.req.raise_for", "Raise a requisition on a requester's behalf", "চাহিদাকারীর পক্ষে চাহিদা তোলা"),
    PermissionDef("br.stock.view", "View current stock", "বর্তমান মজুদ দেখা"),
)
