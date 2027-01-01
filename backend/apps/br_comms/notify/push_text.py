"""What a phone shows for each event, also while it is locked: that something waits, never what, how much or for whom.

The Admin may write other words on the page "Message wording"; values of a paper cannot be used in them."""

from __future__ import annotations

TITLE = {"bn": "পি-ওয়ে এমএমএস", "en": "P-Way MMS"}
_TEXT = {
    "waiting": ("একটি কাগজ আপনার উত্তরের অপেক্ষায় আছে।", "A paper is waiting for your answer."),
    "answered": ("আপনার একটি কাগজের উত্তর এসেছে।", "One of your papers was answered."),
    "items": ("আপনার মালামালের খবর আছে।", "There is news about your items."),
    "transfer": ("একটি স্থানান্তরের খবর আছে।", "There is news about a transfer."),
    "stock": ("একটি মালামালের মজুদ কমে গেছে।", "An item in stock runs low."),
    "return": ("মাসিক রিটার্নের খবর আছে।", "There is news about a monthly return."),
    "other": ("আপনার একটি নতুন বার্তা আছে।", "You have a new message."),
}
_GROUP = {
    "waiting": (
        "br.approval.next_step", "br.approval.reminder", "br.approval.den_may_act", "br.audit.submitted",
        "br.damage.submitted", "br.direct_out.approval_needed", "br.direct_out.submitted", "br.opening.submitted",
        "br.pr.submitted", "br.req.created", "br.req.return_requested", "br.return.reopen_requested",
        "br.stock_in.submitted", "br.transfer.requested", "br.transfer.report_submitted",
    ),
    "answered": (
        "br.paper.approved", "br.paper.sent_back", "br.paper.rejected", "br.direct_out.ready",
        "br.direct_out.rejected", "br.direct_out.sent_back", "br.pr.approved", "br.req.approved", "br.req.rejected",
        "br.req.sent_back", "br.req.return_accepted", "br.req.return_refused", "br.stock_in.approved",
        "br.stock_in.rejected", "br.stock_in.sent_back",
    ),
    "items": ("br.direct_out.posted", "br.req.ready", "br.req.issued", "br.req.stock_arrived", "br.req.raised_for"),
    "transfer": ("br.transfer.ordered", "br.transfer.dispatched", "br.transfer.received", "br.transfer.shortage"),
    "stock": ("br.stock.below_reorder",),
    "return": ("br.return.drafted", "br.return.reminder", "br.return.submitted", "br.return.not_submitted"),
}  # fmt: skip
_OF = {code: group for group, codes in _GROUP.items() for code in codes}


def default_text(code: str, lang: str) -> tuple[str, str]:
    """(title, body) of the push for this event."""
    bn, en = _TEXT[_OF.get(code, "other")]
    return TITLE[lang], bn if lang == "bn" else en


def known_codes() -> set[str]:
    return set(_OF)
