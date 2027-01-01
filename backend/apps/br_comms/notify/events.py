"""The events of docs/modules/*.md ("Events (notification catalogue)"), registered with the catalogue.

Modules that are built later call `emit()` with these codes; a module that needs a new event adds it here (or calls
`register_event` from its own `apps.py`). `test_catalogue_complete` fails when code emits an unregistered event."""

from __future__ import annotations

from .catalogue import register_event

# kinds shared by the monitoring chain
_CHAIN = ("SCOPE_POST:AEN", "SCOPE_POST:SAEN", "SCOPE_POST:DEN")
_STORE = ("OFFICE_POST:SSAE", "OFFICE_POST:SK")


_TRANSFER = ("challan_no", "source_name", "destination_name", "item_name", "qty", "uom")


def register_all() -> None:
    r = register_event
    # br_org
    r("br.office.created", "br_org", "অফিস তৈরি", "Office created", ("ADMIN",), admin_copy=True)
    r(
        "br.user.created",
        "br_org",
        "ব্যবহারকারী তৈরি",
        "User created",
        ("SUBJECT", "ADMIN"),
        variables=("person",),
        admin_copy=True,
    )
    r(
        "br.role.assigned",
        "br_org",
        "ভূমিকা প্রদান",
        "Role assigned",
        ("SUBJECT", "ADMIN"),
        variables=("person",),
        admin_copy=True,
    )
    # br_comms
    r(
        "br.otp.locked",
        "br_comms",
        "ওটিপি অ্যাকাউন্ট লক",
        "Sign-in locked after failed codes",
        ("ADMIN",),
        variables=("username",),
        admin_copy=True,
    )
    r(
        "br.login.password_changed",
        "br_login",
        "পাসওয়ার্ড পরিবর্তন",
        "Password changed",
        ("SUBJECT",),
    )
    r(
        "br.approval.next_step",
        "br_store",
        "পরের ধাপের অনুমোদন",
        "Approval reaches the next step",
        ("APPROVER",),
        variables=("document", "paper", "detail"),
    )
    r(
        "br.approval.reminder",
        "br_store",
        "অনুমোদন বাকি, স্মরণ",
        "Reminder: an approval still waits",
        ("APPROVER",),
        variables=("document", "paper", "detail"),
    )
    r(
        "br.approval.den_may_act",
        "br_store",
        "উত্তর আসেনি, ডিইএন এখন সিদ্ধান্ত দিতে পারবেন",
        "No answer: the DEN may decide now",
        ("APPROVER",),
        variables=("document", "paper", "detail"),
    )
    r(
        "br.paper.approved",
        "br_store",
        "আপনার কাগজ অনুমোদিত",
        "Your paper was approved",
        ("SUBJECT",),
        variables=("document", "paper", "detail"),
    )
    r(
        "br.paper.sent_back",
        "br_store",
        "আপনার কাগজ ফেরত এসেছে",
        "Your paper was sent back",
        ("SUBJECT",),
        variables=("document", "paper", "detail", "reason"),
    )
    r(
        "br.paper.rejected",
        "br_store",
        "আপনার কাগজ বাতিল হয়েছে",
        "Your paper was rejected",
        ("SUBJECT",),
        variables=("document", "paper", "detail", "reason"),
    )
    r(
        "br.email.cap_reached",
        "br_comms",
        "ইমেইল দৈনিক সীমা",
        "E-mail daily cap reached",
        ("ADMIN",),
        variables=("cap", "send_on"),
        admin_copy=True,
    )
    r(
        "br.sms.near_limit",
        "br_comms",
        "এসএমএসের দৈনিক সীমা কাছে",
        "Daily SMS limit is near",
        ("ADMIN",),
        variables=("used", "limit"),
        admin_copy=True,
    )
    # br_items
    r("br.opening.submitted", "br_items", "প্রারম্ভিক স্টক জমা", "Opening stock submitted", ("APPROVER",))
    r(
        "br.opening.locked",
        "br_items",
        "প্রারম্ভিক স্টক লক",
        "Opening stock locked",
        (*_STORE, "SCOPE_POST:AEN", "SCOPE_POST:SAEN"),
    )
    r(
        "br.stock.below_reorder",
        "br_items",
        "স্টক পুনঃঅর্ডার স্তরের নিচে",
        "Stock below reorder level",
        (*_STORE, "SCOPE_POST:AEN", "SCOPE_POST:SAEN"),
        variables=("item_name", "qty"),
    )
    # br_map
    r("br.map.edited", "br_map", "মানচিত্র সম্পাদিত", "Map edited", ("ADMIN",), admin_copy=True)
    # br_store (requisitions, direct out, damage)
    r(
        "br.direct_out.submitted",
        "br_store",
        "সরাসরি ইস্যু জমা",
        "Direct out submitted",
        ("APPROVER",),
        variables=("challan_no",),
    )
    r(
        "br.direct_out.approval_needed",
        "br_store",
        "সরাসরি ইস্যুর অনুমোদন প্রয়োজন",
        "Direct out needs approval",
        ("APPROVER",),
        variables=("challan_no",),
    )
    r(
        "br.direct_out.posted",
        "br_store",
        "সরাসরি ইস্যু সম্পন্ন",
        "Direct out posted",
        ("REQUESTER", "OFFICE_POST:SSAE"),
        variables=("challan_no", "who", "items"),
    )
    r(
        "br.direct_out.code_sent",
        "br_store",
        "স্টক আউটের কোড পাঠানো হয়েছে",
        "Stock out code sent",
        ("SUBJECT",),
        variables=("who", "items"),
    )
    r(
        "br.direct_out.denied",
        "br_store",
        "স্টক আউট: এসএসএই-এর নির্দেশ নয়",
        "Stock out: not the SSAE's instruction",
        ("SUBJECT",),
        variables=("who", "items"),
    )
    r(
        "br.stock_out.daily",
        "br_store",
        "দৈনিক স্টক আউটের তালিকা",
        "Daily list of stock out",
        ("OFFICE_POST:AEN", "OFFICE_POST:SAEN"),
        variables=("day", "count", "list"),
    )
    r(
        "br.direct_out.ready",
        "br_store",
        "সরাসরি ইস্যু অনুমোদিত, সম্পন্ন করুন",
        "Direct out approved: complete it",
        ("SUBJECT",),
        variables=("challan_no",),
    )
    r(
        "br.direct_out.rejected",
        "br_store",
        "সরাসরি ইস্যু বাতিল",
        "Direct out rejected",
        ("SUBJECT",),
        variables=("challan_no", "reason"),
    )
    r(
        "br.direct_out.sent_back",
        "br_store",
        "সরাসরি ইস্যু ফেরত",
        "Direct out sent back",
        ("SUBJECT",),
        variables=("reason",),
    )
    r(
        "br.stock_in.submitted",
        "br_store",
        "স্টক ইন অনুমোদনের জন্য জমা",
        "Stock in submitted for approval",
        ("APPROVER",),
        variables=(),
    )
    r(
        "br.stock_in.approved",
        "br_store",
        "স্টক ইন অনুমোদিত",
        "Stock in approved",
        ("SUBJECT",),
        variables=("number",),
    )
    r(
        "br.stock_in.sent_back",
        "br_store",
        "স্টক ইন ফেরত",
        "Stock in sent back",
        ("SUBJECT",),
        variables=("reason",),
    )
    r(
        "br.stock_in.rejected",
        "br_store",
        "স্টক ইন বাতিল",
        "Stock in rejected",
        ("SUBJECT",),
        variables=("reason",),
    )
    r("br.req.created", "br_store", "চাহিদা তৈরি", "Requisition created", _STORE)
    r(
        "br.req.raised_for",
        "br_store",
        "আপনার জন্য চাহিদা তোলা হয়েছে",
        "A requisition was raised for you",
        ("REQUESTER",),
    )
    r("br.req.approved", "br_store", "চাহিদা অনুমোদিত", "Requisition approved", ("REQUESTER",))
    r("br.req.rejected", "br_store", "চাহিদা বাতিল", "Requisition rejected", ("REQUESTER",), variables=("reason",))
    r("br.req.sent_back", "br_store", "চাহিদা ফেরত", "Requisition sent back", ("REQUESTER",), variables=("reason",))
    r(
        "br.req.stock_arrived",
        "br_store",
        "চাহিদার মালামাল স্টোরে পৌঁছেছে",
        "Items for your requisition reached the store",
        ("REQUESTER",),
    )
    r("br.req.ready", "br_store", "মালামাল প্রস্তুত", "Items ready to collect", ("REQUESTER",))
    r(
        "br.req.issued",
        "br_store",
        "চাহিদার মালামাল দেওয়া হয়েছে",
        "Items of a requisition were handed out",
        ("REQUESTER",),
        variables=("challan_no", "items"),
    )
    _back = ("item_name", "qty", "uom")
    r("br.req.return_requested", "br_store", "ফেরতের অনুরোধ", "Return requested", _STORE, variables=_back)
    r("br.req.return_accepted", "br_store", "ফেরত গৃহীত", "Return accepted", ("REQUESTER",), variables=_back)
    r("br.req.return_refused", "br_store", "ফেরত গৃহীত হয়নি", "Return refused", ("REQUESTER",), variables=_back)
    r("br.recovery.due", "br_store", "মালামাল ফেরতের সময়", "Recovery due", ("OFFICE_POST:SK",))
    r("br.audit.submitted", "br_store", "মজুদ যাচাই জমা", "Stock count submitted", ("APPROVER",))
    r(
        "br.damage.submitted",
        "br_store",
        "ক্ষতির প্রতিবেদন জমা",
        "Damage report submitted",
        ("APPROVER",),
        variables=("item_name", "qty", "uom"),
    )
    # br_transfer (the destination or the other store is named with `extra_office_ids`)
    r("br.transfer.requested", "br_transfer", "স্থানান্তরের অনুরোধ", "Transfer requested", ("APPROVER",))
    _moving = (*_STORE, "SUBJECT")  # SUBJECT: the officer who ordered it
    r("br.transfer.ordered", "br_transfer", "স্থানান্তরের আদেশ", "Transfer ordered", _moving, variables=_TRANSFER)
    r(
        "br.transfer.dispatched",
        "br_transfer",
        "স্থানান্তর পাঠানো হয়েছে",
        "Transfer dispatched",
        _moving,
        variables=_TRANSFER,
    )
    r(
        "br.transfer.report_submitted",
        "br_transfer",
        "স্থানান্তরের পরিদর্শন প্রতিবেদন জমা",
        "Transfer inspection report submitted",
        ("APPROVER",),
        variables=_TRANSFER,
    )
    r(
        "br.transfer.received",
        "br_transfer",
        "স্থানান্তর গৃহীত",
        "Transfer received",
        (*_STORE, "REQUESTER", "SUBJECT", "ACTOR"),  # SUBJECT: the officer who ordered it
        variables=_TRANSFER,
    )
    r(
        "br.transfer.shortage",
        "br_transfer",
        "স্থানান্তরে ঘাটতি",
        "Transfer shortage",
        ("APPROVER", "ACTOR", "SUBJECT", "SCOPE_POST:DEN"),  # APPROVER: the source store answers the write-off
        variables=_TRANSFER,
    )
    # br_purchase
    r("br.pr.submitted", "br_purchase", "ক্রয়ের চাহিদা জমা", "Purchase requisition submitted", ("APPROVER",))
    r(
        "br.pr.approved",
        "br_purchase",
        "ক্রয়ের চাহিদা অনুমোদিত",
        "Purchase requisition approved",
        ("REQUESTER", "OFFICE_POST:SSAE"),
    )
    r("br.pr.received", "br_purchase", "ক্রয়ের মালামাল গৃহীত", "Purchase received", ("REQUESTER",))
    # br_reports (B.R.E/1730)
    r("br.return.drafted", "br_reports", "মাসিক রিটার্ন খসড়া", "Monthly return drafted", _STORE, variables=("month",))
    r(
        "br.return.reminder",
        "br_reports",
        "মাসিক রিটার্ন স্মরণ",
        "Monthly return reminder",
        _STORE,
        variables=("month",),
    )
    r(
        "br.return.submitted",
        "br_reports",
        "মাসিক রিটার্ন জমা",
        "Monthly return submitted",
        (*_CHAIN, "SCOPE_POST:CE", "SCOPE_POST:ADG-INFRA"),
        variables=("month",),
    )
    r(
        "br.return.not_submitted",
        "br_reports",
        "মাসিক রিটার্ন জমা হয়নি",
        "Monthly return not submitted",
        ("OFFICE_POST:SSAE", *_CHAIN),
        variables=("month",),
    )
    r(
        "br.report.scheduled",
        "br_reports",
        "নির্ধারিত রিপোর্ট",
        "Scheduled report",
        ("SUBJECT",),
        variables=("report", "report_en", "date"),
    )
    r(
        "br.return.reopen_requested",
        "br_reports",
        "রিটার্ন পুনরায় খোলার অনুরোধ",
        "Return re-open requested",
        ("SCOPE_POST:DEN",),
        variables=("month",),
    )
