from django.apps import AppConfig


class BrStoreConfig(AppConfig):
    name = "apps.br_store"
    label = "br_store"
    verbose_name = "BR: Store stock flows: direct out, stock in, requisitions, returns, audit"

    def ready(self) -> None:
        from apps.inventory.services import door

        from . import (
            approval_notices,
            rulebook,
            selectors,
            services_audit,
            services_in,
            services_limits,
            services_memo,
            services_move,
            services_out,
            services_req,
            services_return,
            services_reverse,
            services_waiting,
        )

        services_out.register()
        services_in.register()
        services_move.register()
        services_audit.register()
        services_req.register()
        services_return.register()
        services_reverse.register()
        services_waiting.register()
        services_limits.register()
        services_memo.register()
        door.close_for(selectors.keeps_stock_of)
        rulebook.register()
        approval_notices.connect()
