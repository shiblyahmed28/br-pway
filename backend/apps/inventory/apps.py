from django.apps import AppConfig


class InventoryConfig(AppConfig):
    name = "apps.inventory"
    label = "inventory"
    verbose_name = "Inventory"

    def ready(self) -> None:
        from apps.warehouses.stock_presence import register_stock_presence
        from core.common import events

        from . import handlers
        from .presence import DatabaseStockPresence

        register_stock_presence(DatabaseStockPresence())
        events.subscribe("organizations.organization.created", handlers.on_organization_created)
