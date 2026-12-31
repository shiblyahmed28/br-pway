"""Clear the business records of a demo install (10.1, D-BR-099), so the demo story can be told again.

The ledger is append-only: its rows cannot be deleted one by one, by design. A demo database is started over by emptying
the ledger tables together with everything that points at them, in one transaction. What stays: offices, people
(those made by the browser tests are made inactive), roles, items, places, settings, the map and the audit log. Never
on a real install (`BR_DEMO_MODE`), and never when another organisation on the same database has stock of its own."""

from __future__ import annotations

from uuid import UUID

from django.apps import apps
from django.db import connection, transaction
from django.db.models import ProtectedError

from apps.br_comms.models import Delivery, EmailOutbox, SmsOutbox
from apps.masterdata.models import Category, Item, ItemType
from core.files.models import Attachment
from core.settings_registry.models import NumberSeries

from . import seeding, services, services_hrm
from .models import Employee

# The first tables of each business record; every table with a foreign key to one of these is emptied with it.
ROOTS = (
    "inventory_inventorytransaction", "inventory_transactionline", "inventory_inventorymovement",
    "inventory_inventorybalance", "inventory_itemvaluation", "inventory_stockdocument", "inventory_stockreservation",
    "inventory_stocktransfer", "workflow_requisition", "workflow_approvalinstance", "br_store_sourcebatch",
    "br_store_auditsheet", "br_store_brformdraft", "br_transfer_transferrequest", "br_purchase_purchaserequisition",
    "br_reports_monthlyreturn", "br_dash_dailysnapshot", "br_items_openingsession", "br_items_reordercrossing",
    "br_items_reorderlevel", "br_store_issuelimit", "br_store_postlimit",
    "br_store_officeenforcement", "br_store_memoentry", "br_store_memocounter",
)  # fmt: skip
# Tables that must never be reached through a foreign key: masters, people, settings, the map.
KEEP = ("masterdata_item", "br_org_office", "br_org_employee", "accounts_user", "warehouses_warehouse", "br_map_place")
DOCUMENTS = ("br_store.", "br_transfer.", "br_purchase.")  # owners of attached papers


def _tables() -> list[str]:
    """The roots and everything that points at them."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT conrelid::regclass::text, confrelid::regclass::text FROM pg_constraint WHERE contype = 'f'"
        )
        links = cursor.fetchall()
    found = set(ROOTS)
    while more := {child for child, parent in links if parent in found} - found:
        found |= more
    if wrong := found.intersection(KEEP):
        raise seeding.SeedError(f"Refusing to clear: {', '.join(sorted(wrong))} would be emptied too.")
    return sorted(found)


def _others(tables: list[str], organization_id: UUID) -> list[str]:
    """The tables that hold rows of another organisation."""
    out = []
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT table_name FROM information_schema.columns "
            "WHERE column_name = 'organization_id' AND table_name = ANY(%s)",
            [tables],
        )
        for (table,) in cursor.fetchall():
            name = connection.ops.quote_name(table)
            cursor.execute(f"SELECT 1 FROM {name} WHERE organization_id <> %s LIMIT 1", [organization_id])  # noqa: S608
            if cursor.fetchone():
                out.append(table)
    return sorted(out)


@transaction.atomic
def clear_business_data() -> dict[str, int]:
    """Empty every business record of the BR organisation. Returns {what: rows}."""
    seeding.require_demo_mode()
    organization = services.br_organization()
    tables = _tables()
    if others := _others(tables, organization.pk):
        raise seeding.SeedError(f"Refusing to clear: another organisation has rows in {', '.join(others)}.")
    counts: dict[str, int] = {}
    with connection.cursor() as cursor:
        for table in tables:
            cursor.execute(f"SELECT count(*) FROM {connection.ops.quote_name(table)}")  # noqa: S608
            if rows := cursor.fetchone()[0]:
                counts[table] = rows
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")  # TRUNCATE refuses while checks are waiting
        cursor.execute("TRUNCATE " + ", ".join(connection.ops.quote_name(t) for t in tables))
        cursor.execute("SET CONSTRAINTS ALL DEFERRED")
    for name, rows in (("messages", Delivery), ("e-mails", EmailOutbox), ("SMS", SmsOutbox)):
        counts[name] = rows.objects.all().delete()[0]
    for prefix in DOCUMENTS:
        counts["papers"] = counts.get("papers", 0) + (
            Attachment.objects.filter(organization=organization, owner_type__startswith=prefix).delete()[0]
        )
    counts["number series"] = NumberSeries.objects.filter(organization=organization).update(next_value=1)
    # what the automatic browser tests left in the item list
    left = Item.objects.filter(organization=organization, name_en__startswith="E2E ")
    categories = set(left.values_list("category_id", flat=True))
    kinds = set(left.values_list("item_type_id", flat=True))
    counts["test items"] = left.count()
    # a clean-up that made one of them still points at it (the batch is a test record too): let go of the item first
    CleanupGroup = apps.get_model("br_items", "CleanupGroup")  # br_items sits above br_org: no import
    CleanupGroup.objects.filter(organization=organization, item__in=left).update(item=None)
    CleanupGroup.objects.filter(organization=organization, merge_item__in=left).update(merge_item=None)
    left.delete()
    # the work types the browser tests added ("E2E449758"): test records like the items; one that something still
    # points at stays (it is switched off already)
    WorkType = apps.get_model("br_store", "WorkType")
    counts["test work types"] = 0
    for work_type in WorkType.objects.filter(organization=organization, code__startswith="E2E"):
        try:
            with transaction.atomic():
                work_type.delete()
            counts["test work types"] += 1
        except ProtectedError:
            pass
    # and the people the tests made ("Test Keeper 1234567", "Manual Test ..." from a walk in the browser):
    # never deleted, but no longer active
    people = Employee.objects.filter(
        organization=organization,
        is_active=True,
        name_en__regex=r"^(Test Keeper [0-9]+|Manual Test .+|Mobile Only Test)$",
    )
    counts["test people"] = 0
    for person in people:
        services_hrm.set_employee_active(person, False)
        counts["test people"] += 1
    used = Item.objects.filter(organization=organization)
    Category.objects.filter(pk__in=categories).exclude(pk__in=used.values("category_id")).delete()
    ItemType.objects.filter(pk__in=kinds).exclude(pk__in=used.values("item_type_id")).delete()
    return {k: v for k, v in counts.items() if v}
