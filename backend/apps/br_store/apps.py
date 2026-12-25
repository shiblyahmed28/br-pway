from django.apps import AppConfig


class BrStoreConfig(AppConfig):
    name = "apps.br_store"
    label = "br_store"
    verbose_name = "BR: Store stock flows: direct out, stock in, requisitions, returns, audit"

    def ready(self) -> None:
        from . import approval_notices, services_audit, services_in, services_move, services_out, services_req

        services_out.register()
        services_in.register()
        services_move.register()
        services_audit.register()
        services_req.register()
        approval_notices.connect()
