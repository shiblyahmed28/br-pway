import type { IconName } from '../icons';

/** Sidebar groups, in mockup order (docs/mockup/theme.html): daily work, stock and reports, monitoring, admin, help. */
export const BR_MENU_GROUPS = ['daily', 'stock', 'monitoring', 'admin', 'help'] as const;
export type BrMenuGroup = (typeof BR_MENU_GROUPS)[number];

export interface BrMenuEntry {
  key: string;
  route: string;
  icon: IconName;
  /** Key in the `br-shell` namespace, e.g. `menu.dashboard`. */
  label_key: string;
  /** Shown to users holding this permission. `null` = every signed-in user. Later prompts set real codes. */
  permission: string | null;
  group: BrMenuGroup;
  /** Names a badge count provider (e.g. `approvals.pending`); the shell looks it up in BADGE_SOURCES. */
  badgeSource?: string;
  /** Hidden from people who hold this permission (a read-only entry that an editing entry replaces). */
  hideWith?: string;
}

/** Later prompts append entries here. */
export const BR_MENU: BrMenuEntry[] = [
  {
    key: 'dashboard',
    route: '/br/dashboard',
    icon: 'dashboard',
    label_key: 'menu.dashboard',
    permission: null,
    group: 'daily',
  },
  {
    key: 'map',
    route: '/br/map',
    icon: 'warehouse',
    label_key: 'menu.map',
    permission: 'br.map.view',
    group: 'monitoring',
  },
  {
    key: 'org',
    route: '/br/org',
    icon: 'warehouse',
    label_key: 'menu.org',
    permission: 'br.org.manage',
    group: 'admin',
  },
  {
    key: 'org-view',
    route: '/br/org',
    icon: 'warehouse',
    label_key: 'menu.orgView',
    permission: 'br.org.view',
    hideWith: 'br.org.manage',
    group: 'monitoring',
  },
  {
    key: 'users',
    route: '/br/users',
    icon: 'users',
    label_key: 'menu.users',
    permission: 'br.hrm.manage',
    group: 'admin',
  },
  {
    key: 'acting',
    route: '/br/acting',
    icon: 'users',
    label_key: 'menu.acting',
    permission: 'br.acting.manage',
    group: 'admin',
  },
  {
    key: 'gangs',
    route: '/br/gangs',
    icon: 'item',
    label_key: 'menu.gangs',
    permission: 'br.hrm.manage_own',
    group: 'daily',
  },
  {
    key: 'gangs-admin',
    route: '/br/gangs',
    icon: 'item',
    label_key: 'menu.gangsAdmin',
    permission: 'br.hrm.manage',
    hideWith: 'br.hrm.manage_own',
    group: 'admin',
  },
  {
    key: 'direct-out',
    route: '/br/out',
    icon: 'item',
    label_key: 'menu.directOut',
    permission: 'br.store.issue',
    group: 'daily',
  },
  {
    key: 'stock-in',
    route: '/br/in',
    icon: 'item',
    label_key: 'menu.stockIn',
    permission: 'br.store.receive',
    group: 'daily',
  },
  {
    key: 'requisitions',
    route: '/br/requisitions',
    icon: 'item',
    label_key: 'menu.requisitions',
    permission: 'workflow.requisition.create',
    group: 'daily',
  },
  {
    key: 'returns',
    route: '/br/returns',
    icon: 'item',
    label_key: 'menu.returns',
    permission: 'br.store.receive',
    group: 'daily',
  },
  {
    key: 'transfer',
    route: '/br/transfer',
    icon: 'item',
    label_key: 'menu.transfer',
    permission: 'br.transfer.dispatch',
    group: 'daily',
  },
  {
    key: 'transfer-order',
    route: '/br/transfer',
    icon: 'item',
    label_key: 'menu.transfer',
    permission: 'br.transfer.order',
    hideWith: 'br.transfer.dispatch',
    group: 'monitoring',
  },
  {
    key: 'transfer-view',
    route: '/br/transfer',
    icon: 'item',
    label_key: 'menu.transfer',
    permission: 'br.transfer.view',
    hideWith: 'br.transfer.order',
    group: 'monitoring',
  },
  {
    key: 'purchase',
    route: '/br/pr',
    icon: 'item',
    label_key: 'menu.purchase',
    permission: 'br.pr.view',
    group: 'daily',
  },
  {
    key: 'monthly',
    route: '/br/monthly',
    icon: 'item',
    label_key: 'menu.monthly',
    permission: 'br.reports.view',
    group: 'daily',
  },
  {
    key: 'reports',
    route: '/br/reports',
    icon: 'item',
    label_key: 'menu.reports',
    permission: 'br.reports.view',
    group: 'stock',
  },
  {
    key: 'memo',
    route: '/br/memo-register',
    icon: 'item',
    label_key: 'menu.memo',
    permission: 'br.reports.view',
    group: 'stock',
  },
  {
    key: 'approvals',
    route: '/br/approvals',
    icon: 'item',
    label_key: 'menu.approvals',
    badgeSource: 'approvals.pending',
    permission: null,
    group: 'daily',
  },
  {
    key: 'stock',
    route: '/br/stock',
    icon: 'item',
    label_key: 'menu.stock',
    permission: 'br.stock.view',
    group: 'stock',
  },
  {
    key: 'audit',
    route: '/br/audit',
    icon: 'item',
    label_key: 'menu.audit',
    permission: 'br.audit.run',
    group: 'stock',
  },
  {
    key: 'opening',
    route: '/br/opening',
    icon: 'item',
    label_key: 'menu.opening',
    permission: 'br.opening.enter',
    group: 'stock',
  },
  {
    key: 'opening-approve',
    route: '/br/opening',
    icon: 'item',
    label_key: 'menu.opening',
    permission: 'br.opening.approve',
    hideWith: 'br.opening.enter',
    group: 'stock',
  },
  {
    key: 'item-master',
    route: '/br/items',
    icon: 'item',
    label_key: 'menu.itemMaster',
    permission: 'br.items.manage',
    group: 'admin',
  },
  {
    key: 'item-list',
    route: '/br/items',
    icon: 'item',
    label_key: 'menu.itemMaster',
    permission: 'br.items.view',
    hideWith: 'br.items.manage',
    group: 'stock',
  },
  {
    key: 'item-cleanup',
    route: '/br/items/cleanup',
    icon: 'item',
    label_key: 'menu.itemCleanup',
    permission: 'br.items.manage',
    group: 'admin',
  },
  {
    key: 'store-settings',
    route: '/br/settings/store',
    icon: 'item',
    label_key: 'menu.storeSettings',
    permission: 'br.settings.manage',
    group: 'admin',
  },
  {
    key: 'notify-matrix',
    route: '/br/settings/notifications',
    icon: 'bell',
    label_key: 'menu.notifyMatrix',
    permission: 'br.notify.manage',
    group: 'admin',
  },
  {
    key: 'notify-templates',
    route: '/br/settings/templates',
    icon: 'item',
    label_key: 'menu.notifyTemplates',
    permission: 'br.notify.manage',
    group: 'admin',
  },
  {
    key: 'notify-deliveries',
    route: '/br/settings/deliveries',
    icon: 'item',
    label_key: 'menu.notifyDeliveries',
    permission: 'br.notify.log',
    group: 'admin',
  },
  {
    key: 'audit-log',
    route: '/admin/audit',
    icon: 'item',
    label_key: 'menu.auditLog',
    permission: 'audit.log.view',
    group: 'admin',
  },
  {
    key: 'sms-outbox',
    route: '/br/dev/sms-outbox',
    icon: 'bell',
    label_key: 'menu.smsOutbox',
    permission: 'br.notify.log',
    group: 'admin',
  },
  {
    key: 'otp-preference',
    route: '/br/otp-preference',
    icon: 'bell',
    label_key: 'menu.otpPreference',
    permission: null,
    group: 'help',
  },
  {
    key: 'help',
    route: '/br/help',
    icon: 'item',
    label_key: 'menu.help',
    permission: null,
    group: 'help',
  },
];

export interface BrMenuSection {
  group: BrMenuGroup;
  entries: BrMenuEntry[];
}

/** Entries the user may see, grouped in the fixed group order; empty groups are dropped. */
export function visibleMenu(
  can: (permission: string) => boolean,
  entries: readonly BrMenuEntry[] = BR_MENU,
): BrMenuSection[] {
  return BR_MENU_GROUPS.map((group) => ({
    group,
    entries: entries.filter(
      (e) =>
        e.group === group &&
        (e.permission === null || can(e.permission)) &&
        !(e.hideWith && can(e.hideWith)),
    ),
  })).filter((s) => s.entries.length > 0);
}
