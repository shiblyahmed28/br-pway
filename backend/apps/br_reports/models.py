"""br_reports: the monthly return of one store and month (docs/modules/br_reports.md, docs/DATABASE.md §br_reports).

The papers themselves (PDF, Excel) are never stored: they are made from the ledger on demand (`bre1730`), and a locked
month does not change because nothing is posted into it."""

from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel


class ReturnStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    CHECKED = "CHECKED", "Checked by the Store Keeper"
    SUBMITTED = "SUBMITTED", "Submitted"
    LOCKED = "LOCKED", "Submitted and locked"
    NOT_SUBMITTED = "NOT_SUBMITTED", "Not submitted by the due date"
    REOPEN_REQUESTED = "REOPEN_REQUESTED", "Re-open requested"
    REOPENED = "REOPENED", "Re-opened"


EDITABLE = (ReturnStatus.DRAFT, ReturnStatus.NOT_SUBMITTED, ReturnStatus.REOPENED)
CLOSED = (ReturnStatus.SUBMITTED, ReturnStatus.LOCKED)


class MonthlyReturn(BaseModel, OrgOwnedModel):
    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    year = models.PositiveSmallIntegerField()
    month = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=20, choices=ReturnStatus.choices, default=ReturnStatus.DRAFT)
    due_on = models.DateField()
    drafted_at = models.DateTimeField()
    checked_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    checked_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    submitted_at = models.DateTimeField(null=True, blank=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    was_late = models.BooleanField(default=False)  # the due date passed before it was submitted
    sent_at = models.DateTimeField(
        null=True, blank=True
    )  # the PDF + Excel went out (on submit, or flagged on the due date)
    sent_to = models.JSONField(default=list, blank=True)  # [{"user": id, "name": ..., "email": ...}] who got the mail
    reminded_on = models.DateField(null=True, blank=True)  # last day a reminder went out
    reopen_reason = models.CharField(max_length=300, blank=True, default="")
    reopen_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "office", "year", "month"], name="uniq_br_return_month"),
            models.CheckConstraint(condition=Q(month__gte=1, month__lte=12), name="br_return_month_valid"),
        ]
        indexes = [models.Index(fields=["office", "status"], name="br_return_office_status_idx")]
