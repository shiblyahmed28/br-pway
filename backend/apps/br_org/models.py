"""br_org: models (docs/DATABASE.md)."""

from django.contrib.contenttypes.models import ContentType
from django.db import models

from core.common.models import BaseModel

SEED_TAG = "br-demo"


class SeedRecord(BaseModel):
    """One row created by `seed_br_demo`. `--reset` deletes exactly the rows listed here, newest first, so demo data can
    be wiped without touching anything a user created. Not a business record: it holds no business data."""

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name="+")
    object_id = models.CharField(max_length=64)  # a pk as text: UUID or integer
    step = models.CharField(max_length=60)
    seed_tag = models.CharField(max_length=30, default=SEED_TAG)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["content_type", "object_id"], name="uniq_br_seed_record")]
        indexes = [models.Index(fields=["seed_tag", "step"])]

    def __str__(self) -> str:
        return f"{self.step}: {self.content_type_id}/{self.object_id}"
