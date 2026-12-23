"""br_reports permission codes (docs/modules/br_reports.md)."""

from core.rbac.registry import PermissionDef, register

register(
    "br_reports",
    PermissionDef("br.reports.view", "View reports", "রিপোর্ট দেখা"),
    PermissionDef("br.reports.schedule", "Schedule emailed reports", "ইমেইলে রিপোর্ট নির্ধারণ"),
    PermissionDef(
        "br.reports.schedule_others", "Schedule emailed reports for other people", "অন্যের জন্য ইমেইলে রিপোর্ট নির্ধারণ"
    ),
    PermissionDef("br.return.check", "Check the monthly return", "মাসিক রিটার্ন যাচাই"),
    PermissionDef("br.return.submit", "Submit the monthly return", "মাসিক রিটার্ন জমা"),
    PermissionDef(
        "br.return.reopen_approve", "Approve re-opening of a submitted return", "জমাকৃত রিটার্ন পুনরায় খোলার অনুমোদন"
    ),
)
