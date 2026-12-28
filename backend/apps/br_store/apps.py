from django.apps import AppConfig


class BrStoreConfig(AppConfig):
    name = "apps.br_store"
    label = "br_store"
    verbose_name = "BR: Store stock flows: direct out, stock in, requisitions, returns, audit"

    def ready(self) -> None:
        from . import (
            approval_notices,
            rulebook,
            services_audit,
            services_in,
            services_limits,
            services_move,
            services_out,
            services_req,
            services_reverse,
            services_waiting,
        )

        services_out.register()
        services_in.register()
        services_move.register()
        services_audit.register()
        services_req.register()
        services_reverse.register()
        services_waiting.register()
        services_limits.register()
        rulebook.register()
        approval_notices.connect()
