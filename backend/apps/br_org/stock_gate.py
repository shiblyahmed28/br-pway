"""br_org: a store whose status is PROPOSED takes no stock (D-BR-048 (1))."""

from __future__ import annotations

from typing import Any

from core.common.exceptions import ValidationFailed


def on_posted(txn: Any, original: Any, actor: Any) -> None:
    """Runs inside every core posting: a PROPOSED store is only an organogram entry until it is PILOTED or ACTIVE."""
    from .models import Office, OfficeStatus

    office = Office.objects.filter(warehouse_id=txn.warehouse_id).first()
    if office is not None and office.status == OfficeStatus.PROPOSED:
        raise ValidationFailed(
            "This store is only proposed. Make it piloted or active before it takes stock.",
            message_bn="এই স্টোরটি শুধু প্রস্তাবিত। স্টক নিতে আগে এটিকে পাইলট বা সক্রিয় করুন।",
            details=[{"field": "office", "code": "store_proposed", "message": "The store is proposed."}],
        )
