"""Label templates and the record of what was printed (CONCEPT §32)."""

from __future__ import annotations

from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel, SoftDeleteModel, VersionedModel


class Layout(models.TextChoices):
    SINGLE = "SINGLE", "One label per page"
    SHEET = "SHEET", "A4 sheet"


class Symbology(models.TextChoices):
    CODE128 = "CODE128", "Code 128"
    QR = "QR", "QR code"
    BOTH = "BOTH", "Code 128 and QR"


class LabelLanguage(models.TextChoices):
    EN = "en", "English"
    BN = "bn", "Bangla"
    BOTH = "both", "English and Bangla"


class PrintFormat(models.TextChoices):
    PDF = "PDF", "PDF"
    ZPL = "ZPL", "ZPL"


class LabelTemplate(BaseModel, OrgOwnedModel, SoftDeleteModel, VersionedModel):
    """`width_mm` x `height_mm` is one label; a SHEET puts `columns` x `rows` of them on A4."""

    code = models.CharField(max_length=30)
    name_en = models.CharField(max_length=100)
    name_bn = models.CharField(max_length=100, blank=True, default="")
    layout = models.CharField(max_length=10, choices=Layout.choices, default=Layout.SINGLE)
    width_mm = models.DecimalField(max_digits=6, decimal_places=2)
    height_mm = models.DecimalField(max_digits=6, decimal_places=2)
    columns = models.PositiveSmallIntegerField(default=1)
    rows = models.PositiveSmallIntegerField(default=1)
    symbology = models.CharField(max_length=10, choices=Symbology.choices, default=Symbology.CODE128)
    language = models.CharField(max_length=4, choices=LabelLanguage.choices, default=LabelLanguage.BOTH)
    fields = models.JSONField(default=list)  # names from `services.templates.FIELDS`, in print order

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "code"], name="identification_template_code_uniq"),
            models.CheckConstraint(
                condition=Q(width_mm__gt=0) & Q(height_mm__gt=0) & Q(columns__gt=0) & Q(rows__gt=0),
                name="identification_template_size",
            ),
        ]

    def __str__(self) -> str:
        return self.code


class LabelPrintJob(BaseModel, OrgOwnedModel):
    """One print request: who printed what, on which template. Rows are only added."""

    template = models.ForeignKey(LabelTemplate, on_delete=models.PROTECT, related_name="+")
    format = models.CharField(max_length=3, choices=PrintFormat.choices)
    targets = models.JSONField(default=list)  # [{"type", "id", "value"}]
    copies = models.PositiveSmallIntegerField(default=1)
    label_count = models.PositiveIntegerField()

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["organization", "created_by"], name="identification_job_by_idx")]
