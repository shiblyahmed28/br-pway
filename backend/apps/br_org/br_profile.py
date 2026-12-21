"""BR's defaults on top of Smart Inventory, as data (applied by `services.apply_br_defaults`, command `br_setup`)."""

ORG_CODE = "BR"
ORG_FIELDS = {
    "name_en": "Bangladesh Railway",
    "name_bn": "বাংলাদেশ রেলওয়ে",
    "default_language": "bn",
    "timezone": "Asia/Dhaka",
    "base_currency": "BDT",
    "brand_color": "#006A4E",
}
THEME_KEY, THEME_VALUE = "br.ui.default_theme", "br-gov"

# SI module flags BR does not use in this PoC. Off for the BR organization. Not listed (left as SI has them):
# gate_pass, condemnation (BR builds its own gate pass and damage flows on them), sms (BR uses the SMS adapter).
MODULES_OFF = ("procurement", "outbound", "custody", "rfid", "ble", "ai")

# Terminology: kind -> (singular en, plural en, bn). The i18n keys are SI's own (`namespace:path`).
KINDS = {
    "warehouse": ("SSAE/WAY", "SSAE/WAY", "SSAE/WAY"),
    "requisition": ("Requisition", "Requisitions", "চাহিদাপত্র"),
    "pool": ("Stock category", "Stock categories", "স্টক ক্যাটাগরি"),
    "grade": ("Grade (condition)", "Grades (condition)", "অবস্থা (ধরণ)"),
    "category": ("Item group", "Item groups", "আইটেম গ্রুপ"),
}
# (i18n key, kind, plural?)
TERM_KEYS = (
    ("analytics:warehouses", "warehouse", True),
    ("analytics:warehouse", "warehouse", False),
    ("analytics:snapshot.warehouse", "warehouse", False),
    ("analytics:category", "category", False),
    ("identification:mass.warehouse", "warehouse", False),
    ("identification:fieldNames.category", "category", False),
    ("inventory:columns.warehouse", "warehouse", False),
    ("inventory:columns.pool", "pool", False),
    ("inventory:columns.grade", "grade", False),
    ("inventory:stock.category", "category", False),
    ("inventory:openingStock.warehouse", "warehouse", False),
    ("inventory:doc.warehouse", "warehouse", False),
    ("inventory:doc.pool", "pool", False),
    ("inventory:doc.grade", "grade", False),
    ("masterdata:categories.title", "category", True),
    ("masterdata:items.category", "category", False),
    ("masterdata:customFields.entities.WAREHOUSE", "warehouse", True),
    ("masterdata:customFields.refs.CATEGORY", "category", False),
    ("masterdata:setup.steps.categories.title", "category", True),
    ("masterdata:setup.steps.warehouses.title", "warehouse", True),
    ("masterdata:stockPools.title", "pool", True),
    ("masterdata:stockGrades.title", "grade", True),
    ("menu:item.requisitions", "requisition", True),
    ("menu:item.warehouses", "warehouse", True),
    ("menu:item.categories", "category", True),
    ("menu:item.stockPools", "pool", True),
    ("menu:item.stockGrades", "grade", True),
    ("rbac:scope.WAREHOUSES", "warehouse", True),
    ("rbac:assign.warehouses", "warehouse", True),
    ("settings:numbering.warehouse", "warehouse", False),
    ("warehouses:title", "warehouse", True),
    ("workflow:types.requisition", "requisition", False),
    ("workflow:inbox.warehouse", "warehouse", False),
    ("workflow:conditions.warehouse_ids", "warehouse", True),
    ("workflow:req.title", "requisition", True),
    ("workflow:req.number", "requisition", False),
)
# Not overridden because SI has no such label: Store keeper (স্টোর কিপার) and Delivery challan (চালান). BR's own i18n
# files (`br-*.json`) carry them from the prompt that builds the screen.


def terms() -> list[tuple[str, str, str]]:
    """(key, text_en, text_bn) for every override."""
    out = []
    for key, kind, plural in TERM_KEYS:
        singular_en, plural_en, bn = KINDS[kind]
        out.append((key, plural_en if plural else singular_en, bn))
    return out
