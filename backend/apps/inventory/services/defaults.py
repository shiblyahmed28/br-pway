"""The statuses and adjustment reasons every organization starts with. Idempotent: found by code, never overwritten,
so an organization's own wording (or a deactivated reason) survives a second run."""

from __future__ import annotations

from core.organizations.models import Organization

from ..models import AdjustmentReason, InventoryStatus, ReasonDirection, StatusCode

# code, name_en, name_bn, counts_as_stock, available_for_issue
SYSTEM_STATUSES: tuple[tuple[str, str, str, bool, bool], ...] = (
    (StatusCode.AVAILABLE, "Available", "প্রাপ্তিসাধ্য", True, True),
    (StatusCode.IN_TRANSIT, "In transit", "পরিবহনে", True, False),
    (StatusCode.DAMAGED, "Damaged", "ক্ষতিগ্রস্ত", True, False),
    (StatusCode.QUARANTINED, "Quarantined", "কোয়ারেন্টাইনে", True, False),
    (StatusCode.LOST, "Lost", "হারানো", False, False),
    (StatusCode.EXPIRED, "Expired", "মেয়াদোত্তীর্ণ", True, False),
    (StatusCode.RETURNED, "Returned", "ফেরত", True, False),
    (StatusCode.DISPOSED, "Disposed", "নিষ্পত্তিকৃত", False, False),
    (StatusCode.SCRAP_PENDING, "Scrap pending", "বাতিলের অপেক্ষায়", True, False),
)  # fmt: skip

# code, name_en, name_bn, direction
SYSTEM_REASONS: tuple[tuple[str, str, str, str], ...] = (
    ("COUNT_CORRECTION", "Count correction", "গণনা সংশোধন", ReasonDirection.EITHER),
    ("FOUND", "Found stock", "পাওয়া মজুত", ReasonDirection.INCREASE),
    ("DAMAGE", "Damaged", "ক্ষতিগ্রস্ত", ReasonDirection.DECREASE),
    ("THEFT", "Theft or loss", "চুরি বা হারানো", ReasonDirection.DECREASE),
    ("LOST", "Lost in custody", "হেফাজতে হারানো", ReasonDirection.DECREASE),
    ("EXPIRY", "Expired", "মেয়াদোত্তীর্ণ", ReasonDirection.DECREASE),
    ("DATA_ENTRY_ERROR", "Data entry error", "তথ্য প্রবেশে ভুল", ReasonDirection.EITHER),
    ("OTHER", "Other (explain in remarks)", "অন্যান্য (মন্তব্যে ব্যাখ্যা করুন)", ReasonDirection.EITHER),
)  # fmt: skip


def ensure_default_statuses(organization: Organization) -> int:
    """Create the system statuses the organization lacks. Returns how many were created."""
    have = set(InventoryStatus.objects.for_org(organization).values_list("code", flat=True))
    rows = [
        InventoryStatus(
            organization=organization,
            code=code,
            name_en=name_en,
            name_bn=name_bn,
            counts_as_stock=counts,
            available_for_issue=available,
            is_system=True,
        )
        for code, name_en, name_bn, counts, available in SYSTEM_STATUSES
        if code not in have
    ]
    InventoryStatus.objects.bulk_create(rows, ignore_conflicts=True)
    return len(rows)


def ensure_default_reasons(organization: Organization) -> int:
    have = set(AdjustmentReason.objects.for_org(organization).values_list("code", flat=True))
    rows = [
        AdjustmentReason(
            organization=organization, code=code, name_en=name_en, name_bn=name_bn, direction=direction, is_system=True
        )
        for code, name_en, name_bn, direction in SYSTEM_REASONS
        if code not in have
    ]
    AdjustmentReason.objects.bulk_create(rows, ignore_conflicts=True)
    return len(rows)


def ensure_defaults(organization: Organization) -> int:
    return ensure_default_statuses(organization) + ensure_default_reasons(organization)
