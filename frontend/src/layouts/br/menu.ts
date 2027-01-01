/** Where a menu word stands: in the row under the blue bar (the order of docs/mockup/theme.html), behind "More", behind
 *  "Master settings", or in the menu of the person. */
export const BR_MENU_GROUPS = ['row', 'more', 'admin', 'person'] as const;
export type BrMenuGroup = (typeof BR_MENU_GROUPS)[number];

export interface BrMenuEntry {
  key: string;
  route: string;
  /** Key in the `br-shell` namespace, e.g. `menu.dashboard`. */
  label_key: string;
  /** Shown to users holding this permission. `null` = every signed-in user. */
  permission: string | null;
  group: BrMenuGroup;
  /** Names a count beside the word: `approvals.pending`. */
  badgeSource?: string;
  /** Hidden from people who hold this permission (a read-only entry that an editing entry replaces). */
  hideWith?: string;
}

export const BR_MENU: BrMenuEntry[] = [
  {
    key: 'dashboard',
    route: '/br/dashboard',
    label_key: 'menu.dashboard',
    permission: null,
    group: 'row',
  },
  {
    key: 'approvals',
    route: '/br/approvals',
    label_key: 'menu.approvals',
    permission: null,
    badgeSource: 'approvals.pending',
    group: 'row',
  },
  {
    key: 'direct-out',
    route: '/br/out',
    label_key: 'menu.directOut',
    permission: 'br.store.issue',
    group: 'row',
  },
  {
    key: 'requisitions',
    route: '/br/requisitions',
    label_key: 'menu.requisitions',
    permission: 'workflow.requisition.create',
    group: 'row',
  },
  {
    key: 'stock-in',
    route: '/br/in',
    label_key: 'menu.stockIn',
    permission: 'br.store.receive',
    group: 'row',
  },
  {
    key: 'transfer',
    route: '/br/transfer',
    label_key: 'menu.transfer',
    permission: 'br.transfer.dispatch',
    group: 'row',
  },
  {
    key: 'transfer-order',
    route: '/br/transfer',
    label_key: 'menu.transfer',
    permission: 'br.transfer.order',
    hideWith: 'br.transfer.dispatch',
    group: 'row',
  },
  {
    key: 'transfer-view',
    route: '/br/transfer',
    label_key: 'menu.transfer',
    permission: 'br.transfer.view',
    hideWith: 'br.transfer.order',
    group: 'row',
  },
  {
    key: 'stock',
    route: '/br/stock',
    label_key: 'menu.stock',
    permission: 'br.stock.view',
    group: 'row',
  },
  {
    key: 'monthly',
    route: '/br/monthly',
    label_key: 'menu.monthly',
    permission: 'br.reports.view',
    group: 'row',
  },
  {
    key: 'returns',
    route: '/br/returns',
    label_key: 'menu.returns',
    permission: 'br.store.receive',
    group: 'row',
  },
  {
    key: 'damage',
    route: '/br/returns?tab=damage',
    label_key: 'menu.damage',
    permission: 'br.store.receive',
    group: 'row',
  },
  {
    key: 'purchase',
    route: '/br/pr',
    label_key: 'menu.purchase',
    permission: 'br.pr.view',
    group: 'row',
  },
  {
    key: 'audit',
    route: '/br/audit',
    label_key: 'menu.audit',
    permission: 'br.audit.run',
    group: 'row',
  },
  {
    key: 'reports',
    route: '/br/reports',
    label_key: 'menu.reports',
    permission: 'br.reports.view',
    group: 'row',
  },
  {
    key: 'map',
    route: '/br/map',
    label_key: 'menu.map',
    permission: 'br.map.view',
    group: 'row',
  },
  {
    key: 'memo',
    route: '/br/memo-register',
    label_key: 'menu.memo',
    permission: 'br.reports.view',
    group: 'more',
  },
  {
    key: 'opening',
    route: '/br/opening',
    label_key: 'menu.opening',
    permission: 'br.opening.enter',
    group: 'more',
  },
  {
    key: 'opening-approve',
    route: '/br/opening',
    label_key: 'menu.opening',
    permission: 'br.opening.approve',
    hideWith: 'br.opening.enter',
    group: 'more',
  },
  {
    key: 'item-list',
    route: '/br/items',
    label_key: 'menu.itemMaster',
    permission: 'br.items.view',
    hideWith: 'br.items.manage',
    group: 'more',
  },
  {
    key: 'gangs',
    route: '/br/gangs',
    label_key: 'menu.gangs',
    permission: 'br.hrm.manage_own',
    group: 'more',
  },
  {
    key: 'org-view',
    route: '/br/org',
    label_key: 'menu.orgView',
    permission: 'br.org.view',
    hideWith: 'br.org.manage',
    group: 'more',
  },
  {
    key: 'store-settings',
    route: '/br/settings/store',
    label_key: 'menu.storeSettings',
    permission: 'br.settings.manage',
    group: 'admin',
  },
  {
    key: 'users',
    route: '/br/users',
    label_key: 'menu.users',
    permission: 'br.hrm.manage',
    group: 'admin',
  },
  {
    key: 'acting',
    route: '/br/acting',
    label_key: 'menu.acting',
    permission: 'br.acting.manage',
    group: 'admin',
  },
  {
    key: 'gangs-admin',
    route: '/br/gangs',
    label_key: 'menu.gangsAdmin',
    permission: 'br.hrm.manage',
    hideWith: 'br.hrm.manage_own',
    group: 'admin',
  },
  {
    key: 'org',
    route: '/br/org',
    label_key: 'menu.org',
    permission: 'br.org.manage',
    group: 'admin',
  },
  {
    key: 'item-master',
    route: '/br/items',
    label_key: 'menu.itemMaster',
    permission: 'br.items.manage',
    group: 'admin',
  },
  {
    key: 'item-cleanup',
    route: '/br/items/cleanup',
    label_key: 'menu.itemCleanup',
    permission: 'br.items.manage',
    group: 'admin',
  },
  {
    key: 'notify-matrix',
    route: '/br/settings/notifications',
    label_key: 'menu.notifyMatrix',
    permission: 'br.notify.manage',
    group: 'admin',
  },
  {
    key: 'notify-templates',
    route: '/br/settings/templates',
    label_key: 'menu.notifyTemplates',
    permission: 'br.notify.manage',
    group: 'admin',
  },
  {
    key: 'notify-deliveries',
    route: '/br/settings/deliveries',
    label_key: 'menu.notifyDeliveries',
    permission: 'br.notify.log',
    group: 'admin',
  },
  {
    key: 'sms-outbox',
    route: '/br/dev/sms-outbox',
    label_key: 'menu.smsOutbox',
    permission: 'br.notify.log',
    group: 'admin',
  },
  {
    key: 'audit-log',
    route: '/admin/audit',
    label_key: 'menu.auditLog',
    permission: 'audit.log.view',
    group: 'admin',
  },
  {
    key: 'otp-preference',
    route: '/br/otp-preference',
    label_key: 'menu.otpPreference',
    permission: null,
    group: 'person',
  },
  {
    key: 'help',
    route: '/br/help',
    label_key: 'menu.help',
    permission: null,
    group: 'person',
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

/** Is this the page of the entry? A tab of a page is its own entry and is then the only one that is marked. */
export function isHere(entry: BrMenuEntry, at: { pathname: string; search: string }): boolean {
  const [path = '', query] = entry.route.split('?');
  if (at.pathname !== path && !at.pathname.startsWith(`${path}/`)) return false;
  if (query) return new URLSearchParams(at.search).get('tab') === query.slice('tab='.length);
  return !BR_MENU.some((e) => e.route.startsWith(`${path}?`) && isHere(e, at));
}
