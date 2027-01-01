"""br_reports: the monthly return of one store and month (docs/modules/br_reports.md, docs/DATABASE.md §br_reports).

The paper of an open month is made from the ledger on demand (`bre1730`). Each submit makes a `ReturnVersion`, which
keeps the PDF and the Excel as they were sent, also after the DEN opens the month again (14.4)."""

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
SENT = (ReturnStatus.SUBMITTED, ReturnStatus.LOCKED, ReturnStatus.REOPEN_REQUESTED)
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
    memo_no = models.CharField(max_length=40, blank=True, default="", db_default="")  # given when it is submitted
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


class ReturnVersion(BaseModel, OrgOwnedModel):
    """One submit of a return: who, when, under which number, to whom, and the two files as they were sent. The files
    are made once, by the worker or by whoever needs them first (`services_versions.keep`)."""

    monthly_return = models.ForeignKey(MonthlyReturn, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveSmallIntegerField()  # 1 for the first submit, 2 after the first re-opening
    checked_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    checked_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    submitted_at = models.DateTimeField(null=True, blank=True)
    memo_no = models.CharField(max_length=40, blank=True, default="")
    was_late = models.BooleanField(default=False)
    sent_to = models.JSONField(default=list, blank=True)  # as MonthlyReturn.sent_to
    event_id = models.UUIDField(null=True, blank=True)  # the message that carried it: a late mail sends these files
    # storage keys of core's file adapter; empty until the files are made
    pdf_file = models.CharField(max_length=300, blank=True, default="")
    pdf_sha256 = models.CharField(max_length=64, blank=True, default="")
    xlsx_file = models.CharField(max_length=300, blank=True, default="")
    xlsx_sha256 = models.CharField(max_length=64, blank=True, default="")
    stored_at = models.DateTimeField(null=True, blank=True)
    # filled when the DEN opens the month again
    reopened_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    reopened_at = models.DateTimeField(null=True, blank=True)
    reopen_reason = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ["number"]
        constraints = [
            models.UniqueConstraint(fields=["monthly_return", "number"], name="uniq_br_return_version"),
        ]


class Frequency(models.TextChoices):
    DAILY = "DAILY", "Every day"
    WEEKLY = "WEEKLY", "Every week"
    MONTHLY = "MONTHLY", "Every month"


class ReportSchedule(BaseModel, OrgOwnedModel):
    """A person's standing order for one catalogued report by e-mail (6.6). The report is made for the owner, as the
    owner, on the day: it holds only what their office scope allows, and a person who lost the right gets nothing."""

    owner = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    report_code = models.CharField(max_length=60)
    fmt = models.CharField(max_length=5, default="pdf")  # pdf | xlsx | docx
    frequency = models.CharField(max_length=8, choices=Frequency.choices, default=Frequency.WEEKLY)
    weekday = models.PositiveSmallIntegerField(default=0)  # WEEKLY: 0 = Monday
    day_of_month = models.PositiveSmallIntegerField(default=1)  # MONTHLY: 1..28
    params = models.JSONField(default=dict, blank=True)  # the filters: office (keys), pool, grade, q
    active = models.BooleanField(default=True)
    last_sent_on = models.DateField(null=True, blank=True)  # Dhaka date of the last dispatch
    last_status = models.CharField(max_length=20, blank=True, default="")  # SENT | NO_EMAIL | LOST_RIGHT | ERROR

    class Meta:
        ordering = ["report_code", "created_at"]
        indexes = [models.Index(fields=["organization", "active"], name="br_sched_active")]


class PaperPrint(BaseModel, OrgOwnedModel):
    """One printed challan, gate pass or receipt (14.2): the random key in its QR code, and when the original was
    printed. Every print after that is a copy."""

    paper_type = models.CharField(max_length=30)  # direct_out, requisition_issue, transfer, receipt
    paper_id = models.UUIDField()
    kind = models.CharField(max_length=12)  # challan, gate_pass, receipt
    key = models.CharField(max_length=43, unique=True)
    original_at = models.DateTimeField(null=True, blank=True)
    original_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    copies = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "paper_type", "paper_id", "kind"], name="uniq_br_paper"),
        ]
