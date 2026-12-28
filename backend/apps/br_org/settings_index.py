"""Every setting key and permission code that the docs/modules/br_*.md tables list (the acceptance list of 0.3).

A test checks that each one is registered with English and Bangla labels, and (when the docs are available) that this
index matches the docs. Setting keys have at most three parts, so three doc names were adjusted: `br.otp.*.*` and
`br.enforce.*.*` use an underscore (`br.otp.login_enabled`, `br.enforce.incharge_<txn>`).
"""

TXN_TYPES = (
    "req_issue",
    "direct_out",
    "direct_in",
    "in_against_pr",
    "in_project",
    "in_contract",
    "in_section_rehab",
    "in_recovered",
    "opening",
    "damage",
    "audit_adj",
    "return",
    "transfer_dispatch",
    "pool_move",
)

SETTING_KEYS: tuple[str, ...] = (
    # br_org
    "br.ui.default_theme",
    # br_comms
    "br.otp.login_enabled",
    "br.otp.channel",
    "br.otp.direct_out_enabled",
    "br.otp.direct_out_recipient",
    "br.otp.req_collect_enabled",
    "br.otp.mobile_signin_enabled",
    "br.email.daily_cap",
    "br.notify.body_retention_days",
    "br.sms.sender",
    # br_items
    "br.chain.opening",
    "br.opening.location",
    "br.opening.rate_required",
    "br.stock.over_sanction_warn",
    # br_store
    *(f"br.enforce.incharge_{txn}" for txn in TXN_TYPES),
    "br.enforce.inspection_transfer",
    "br.inspection.min_value",
    "br.approver.subdiv",
    "br.chain.over_limit",
    "br.chain.damage",
    "br.chain.audit_adj",
    "br.stock_in.rate_required",
    "br.recovery.remind_days",
    # br_transfer
    "br.gatepass.on_dispatch",
    "br.transfer.order_text_bn",
    "br.transfer.inspect_approver_posts",
    # br_purchase
    "br.chain.pr",
    "br.pr.ce_threshold",
    # br_reports
    "br.jobs.return_hour",
    "br.jobs.report_hour",
    "br.return.draft_day",
    "br.return.due_day",
    "br.return.reminder_days_before",
    "br.return.send_not_submitted",
    "br.return.lock_on_submit",
    "br.chain.return_reopen",
    # br_dash (and the mobile app)
    "br.dead_stock.months",
    "br.value.grade_factor",
    "br.mobile.show_qty",
    # br_map
    "br.map.default_view",
    "br.map.label_min_zoom",
)

PERMISSION_CODES: tuple[str, ...] = (
    "br.org.view",
    "br.org.manage",
    "br.roles.manage",
    "br.hrm.manage",
    "br.hrm.manage_own",
    "br.notify.manage",
    "br.notify.log",
    "br.items.manage",
    "br.items.view",
    "br.opening.enter",
    "br.opening.approve",
    "br.store.issue",
    "br.req.raise_for",
    "br.store.receive",
    "br.store.approve",
    "br.issue.approve",
    "br.store.damage",
    "br.store.pool_move",
    "br.settings.manage",
    "br.stock.view",
    "br.audit.run",
    "br.transfer.view",
    "br.transfer.request",
    "br.transfer.order",
    "br.transfer.dispatch",
    "br.transfer.receive",
    "br.transfer.inspect",
    "br.transfer.inspect_approve",
    "br.pr.create",
    "br.pr.approve",
    "br.pr.view",
    "br.pr.close",
    "br.reports.view",
    "br.reports.schedule",
    "br.reports.schedule_others",
    "br.return.check",
    "br.return.submit",
    "br.return.reopen_approve",
    "br.map.view",
    "br.map.edit",
)

# Wildcards in the module docs that the owning prompts make concrete: br.audit.* (4.7), br.opening.* and br.req.*
# (3.4, 4.5), br.transfer.* is concrete above, br.notify.* is concrete above.
