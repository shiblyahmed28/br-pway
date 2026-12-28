"""br_org: models (docs/DATABASE.md)."""

from django.contrib.contenttypes.models import ContentType
from django.db import models

from core.common.models import BaseModel, OrgOwnedModel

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


class OfficeStatus(models.TextChoices):
    """A store goes PROPOSED, PREPARING, LIVE, CLOSED; only a live store moves stock (`golive.py`). An office that is
    not a store is LIVE while it works."""

    PROPOSED = "PROPOSED", "Proposed"
    PREPARING = "PREPARING", "Preparing"
    LIVE = "LIVE", "Live"
    CLOSED = "CLOSED", "Closed"


class OfficeLevel(BaseModel):
    """One band of the organogram: HQ, Zone, Division, Sub-division, SSAE/WAY (the admin can add more)."""

    code = models.CharField(max_length=20, unique=True)
    name_bn = models.CharField(max_length=80)
    name_en = models.CharField(max_length=80)
    rank = models.PositiveSmallIntegerField()  # 1 = top; band order
    band_color = models.CharField(max_length=9)  # the band background in the organogram (docs/mockup/theme.html)
    node_color = models.CharField(max_length=9)  # the office boxes in that band
    is_store = models.BooleanField(default=False)  # true for SSAE/WAY: the office also gets a core warehouse

    class Meta:
        ordering = ["rank"]

    def __str__(self) -> str:
        return self.code


class Office(BaseModel, OrgOwnedModel):
    """A BR office. A profile of a core org unit (one to one) and, for a store level, of a core warehouse (D-BR-003).
    Never create or change the org unit or warehouse directly: `services.create_office` and friends keep them in sync.
    """

    key = models.CharField(max_length=40)  # `SSAE/WAY-CML`, `SUBDIV-DA`, `DEN1-DA` (D-BR-004, D-BR-016)
    display_code = models.CharField(max_length=12)  # BR's own code: `CML`, `DA`
    level = models.ForeignKey(OfficeLevel, on_delete=models.PROTECT, related_name="offices")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    place_bn = models.CharField(max_length=120)  # what the Admin types: রাজবাড়ী
    place_en = models.CharField(max_length=120)
    name_bn = models.CharField(max_length=200)  # what everybody reads: SSAE/WAY-রাজবাড়ী (`naming.py` writes it)
    name_en = models.CharField(max_length=200)
    status = models.CharField(max_length=10, choices=OfficeStatus.choices, default=OfficeStatus.LIVE)
    live_since = models.DateTimeField(null=True, blank=True)  # when the Admin turned the store live
    org_unit = models.OneToOneField("organizations.OrgUnit", on_delete=models.PROTECT, related_name="br_office")
    warehouse = models.OneToOneField(
        "warehouses.Warehouse", null=True, blank=True, on_delete=models.PROTECT, related_name="br_office"
    )
    station_code = models.CharField(max_length=12, null=True, blank=True)  # br_map_station.code (8.1)
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lon = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    address = models.TextField(blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    email = models.CharField(max_length=120, blank=True, default="")
    sort = models.IntegerField(default=0)  # order inside the parent

    class Meta:
        ordering = ["sort", "key"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "key"], name="uniq_br_office_key"),
            models.CheckConstraint(
                condition=models.Q(lat__isnull=True) | models.Q(lat__gte=-90, lat__lte=90), name="br_office_lat_range"
            ),
            models.CheckConstraint(
                condition=models.Q(lon__isnull=True) | models.Q(lon__gte=-180, lon__lte=180), name="br_office_lon_range"
            ),
        ]
        indexes = [models.Index(fields=["organization", "parent"], name="br_office_parent_idx")]

    def __str__(self) -> str:
        return self.key


class RoleType(models.TextChoices):
    MONITORING = "MONITORING", "Monitoring"
    END_USER = "END_USER", "SSAE/WAY end user"


class DashboardType(models.TextChoices):
    HQ = "HQ", "HQ"
    DEN = "DEN", "DEN"
    SUBDIV = "SUBDIV", "AEN/SAEN"
    INCHARGE = "INCHARGE", "Store In-Charge"
    KEEPER = "KEEPER", "Store Keeper"
    ADMIN = "ADMIN", "Admin"
    MOBILE = "MOBILE", "Mobile home"


class ScopeMode(models.TextChoices):
    SELF = "SELF", "The office itself"
    SUBTREE = "SUBTREE", "The office and everything under it"


class OfficeRoleTemplate(BaseModel):
    """The roles every office of a level gets (`create_office_roles`). Editable data: an admin can change the permission
    codes, the scope or the dashboard of a post for offices created from then on."""

    level = models.ForeignKey(OfficeLevel, on_delete=models.PROTECT, related_name="role_templates")
    post = models.CharField(max_length=20)  # SSAE, SK, AEN, SAEN, DEN, CE, ACE, DG, ADG-INFRA, REQ
    name_en = models.CharField(max_length=100)
    name_bn = models.CharField(max_length=100)
    role_type = models.CharField(max_length=12, choices=RoleType.choices)
    dashboard_type = models.CharField(max_length=10, choices=DashboardType.choices)
    permissions = models.JSONField(default=list, blank=True)  # permission codes of the role
    scope_mode = models.CharField(max_length=8, choices=ScopeMode.choices, default=ScopeMode.SUBTREE)
    auto_include = models.BooleanField(default=True)
    own_records_only = models.BooleanField(default=False)  # a requester sees only the records they made
    map_view = models.BooleanField(default=True)
    map_edit = models.BooleanField(default=False)
    sort = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["level__rank", "sort", "post"]
        constraints = [models.UniqueConstraint(fields=["level", "post"], name="uniq_br_role_template_post")]

    def __str__(self) -> str:
        return f"{self.level_id}:{self.post}"


class BrRoleProfile(BaseModel):
    """What BR adds to a core role: its office, type, dashboard and scope rule. The core role holds the permissions and
    the computed scope (`services.refresh_role_scope`); this row holds the rule that computes it."""

    role = models.OneToOneField("rbac.Role", on_delete=models.PROTECT, related_name="br_profile")
    office = models.ForeignKey(Office, on_delete=models.PROTECT, related_name="role_profiles")
    template = models.ForeignKey(
        OfficeRoleTemplate, null=True, blank=True, on_delete=models.SET_NULL, related_name="profiles"
    )  # empty for a custom role
    post = models.CharField(max_length=20)
    role_type = models.CharField(max_length=12, choices=RoleType.choices)
    dashboard_type = models.CharField(max_length=10, choices=DashboardType.choices)
    scope_mode = models.CharField(max_length=8, choices=ScopeMode.choices, default=ScopeMode.SUBTREE)
    auto_include = models.BooleanField(default=True)
    own_records_only = models.BooleanField(default=False)
    extra_offices = models.ManyToManyField(Office, blank=True, related_name="+")
    excluded_offices = models.ManyToManyField(Office, blank=True, related_name="+")
    map_view = models.BooleanField(default=True)
    map_edit = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["office", "post"], name="uniq_br_role_profile_post")]
        indexes = [models.Index(fields=["office"])]

    def __str__(self) -> str:
        return self.role.code


# ---------------------------------------------------------------- mini HRM (1.4)
class StaffType(models.TextChoices):
    OFFICER = "OFFICER", "Officer"
    OPERATOR = "OPERATOR", "Computer operator"
    MATE = "MATE", "Mate"
    KEYMAN = "KEYMAN", "Keyman"
    WAYMAN = "WAYMAN", "Wayman"
    OTHER = "OTHER", "Other"


class OtpChannelPref(models.TextChoices):
    EMAIL = "email", "Email"
    SMS = "sms", "SMS"
    NONE = "none", "None"


class Designation(BaseModel, OrgOwnedModel):
    """A post a person holds (DG, SSAE/Way, Mate...). `staff_type` is the default for new employees."""

    code = models.CharField(max_length=20)
    name_bn = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    staff_type = models.CharField(max_length=10, choices=StaffType.choices, default=StaffType.OTHER)
    sort = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort", "code"]
        constraints = [models.UniqueConstraint(fields=["organization", "code"], name="uniq_br_designation_code")]

    def __str__(self) -> str:
        return self.code


class Section(BaseModel, OrgOwnedModel):
    """A stretch of line a store looks after (e.g. Laksam - Cumilla). `km_from` / `km_to` are decimal km."""

    office = models.ForeignKey(Office, on_delete=models.PROTECT, related_name="sections")  # a store-level office
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    km_from = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    km_to = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    # the line this stretch is on (8.1); set by the map import when the km ranges overlap
    line = models.ForeignKey("br_map.RailLine", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["office__key", "km_from", "name_en"]
        constraints = [
            models.UniqueConstraint(fields=["office", "name_en"], name="uniq_br_section_name"),
            models.CheckConstraint(
                condition=models.Q(km_from__isnull=True)
                | models.Q(km_to__isnull=True)
                | models.Q(km_from__lte=models.F("km_to")),
                name="br_section_km_order",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.office_id}:{self.name_en}"


class Gang(BaseModel, OrgOwnedModel):
    """A gang of the store's section. `office` repeats the section's office so the number is unique per office."""

    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name="gangs")
    office = models.ForeignKey(Office, on_delete=models.PROTECT, related_name="gangs")
    number = models.CharField(max_length=8)
    km_from = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    km_to = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    mate_count = models.PositiveSmallIntegerField(default=0)  # seeded from the Daily Note; real membership = employees
    keyman_count = models.PositiveSmallIntegerField(default=0)
    wayman_count = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["office__key", "number"]
        constraints = [
            models.UniqueConstraint(fields=["office", "number"], name="uniq_br_gang_number"),
            models.CheckConstraint(
                condition=models.Q(km_from__isnull=True)
                | models.Q(km_to__isnull=True)
                | models.Q(km_from__lte=models.F("km_to")),
                name="br_gang_km_order",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.office_id}:{self.number}"


class Employee(BaseModel, OrgOwnedModel):
    """A person of the railway: an officer, a store keeper or a gang member. May have a login (`user`)."""

    employee_no = models.CharField(max_length=30, null=True, blank=True)
    name_bn = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200)
    designation = models.ForeignKey(Designation, on_delete=models.PROTECT, related_name="employees")
    office = models.ForeignKey(Office, on_delete=models.PROTECT, related_name="employees")
    gang = models.ForeignKey(Gang, null=True, blank=True, on_delete=models.PROTECT, related_name="employees")
    staff_type = models.CharField(max_length=10, choices=StaffType.choices, default=StaffType.OTHER)
    mobile = models.CharField(max_length=14, null=True, blank=True)  # 01XXXXXXXXX, the login number
    email = models.CharField(max_length=254, null=True, blank=True)  # stored lower-case
    user = models.OneToOneField("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    otp_channel_pref = models.CharField(max_length=5, choices=OtpChannelPref.choices, default=OtpChannelPref.EMAIL)
    is_active = models.BooleanField(default=True)
    # Pictures live in core files (owner type `br_org.employee`); the signature is printed on challans (D-BR-093).
    photo = models.ForeignKey("files.Attachment", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    signature = models.ForeignKey("files.Attachment", null=True, blank=True, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["name_en", "employee_no"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "employee_no"],
                condition=models.Q(employee_no__isnull=False),
                name="uniq_br_employee_no",
            ),
            models.UniqueConstraint(
                fields=["organization", "mobile"],
                condition=models.Q(mobile__isnull=False),
                name="uniq_br_employee_mobile",
            ),
            models.UniqueConstraint(
                models.functions.Lower("email"),
                "organization",
                condition=models.Q(email__isnull=False),
                name="uniq_br_employee_email_ci",
            ),
        ]
        indexes = [models.Index(fields=["office"]), models.Index(fields=["gang"])]

    def __str__(self) -> str:
        return f"{self.name_en} ({self.office_id})"


class ActingAssignment(BaseModel, OrgOwnedModel):
    """Somebody stands in for the holder of a post, from one date to another (both included, Dhaka days). While it runs,
    codes and approvals of the post go to `person` (`holders.py`). Never deleted: papers of that time show both.
    """

    office = models.ForeignKey(Office, on_delete=models.PROTECT, related_name="acting")
    post = models.CharField(max_length=20)  # SSAE, AEN, SAEN or DEN
    person = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    absent = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    starts_on = models.DateField()
    ends_on = models.DateField()
    reason = models.CharField(max_length=300)
    # the right itself: the role of the post, valid for the same days
    assignment = models.OneToOneField("rbac.RoleAssignment", on_delete=models.PROTECT, related_name="br_acting")
    ended_at = models.DateTimeField(null=True, blank=True)  # taken back before its last day (or before it began)
    ended_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["-starts_on", "office__key", "post"]
        constraints = [
            models.CheckConstraint(condition=models.Q(starts_on__lte=models.F("ends_on")), name="br_acting_dates")
        ]
        indexes = [models.Index(fields=["office", "post", "starts_on"], name="br_acting_post_idx")]

    def __str__(self) -> str:
        return f"{self.post} {self.office_id} {self.starts_on}..{self.ends_on}"
