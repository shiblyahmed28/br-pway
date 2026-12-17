import type { IconName } from './icons';

export interface NavItem {
  id: string;
  path: string;
  icon: IconName;
  /** Key in the `menu` namespace under `item.` */
  labelKey: string;
}
export interface NavGroup {
  /** Key in the `menu` namespace under `group.`; null = ungrouped (top). */
  groupKey: string | null;
  items: NavItem[];
}

// Same structure as the mockup. FUTURE(1.4): the menu is filtered by permission and built from /me/.
export const NAV: NavGroup[] = [
  {
    groupKey: null,
    items: [{ id: 'dashboard', path: '/', icon: 'dashboard', labelKey: 'dashboard' }],
  },
  {
    groupKey: 'inventory',
    items: [
      { id: 'stock', path: '/stock', icon: 'stock', labelKey: 'stockEnquiry' },
      { id: 'issue', path: '/stock-out', icon: 'issue', labelKey: 'stockOut' },
      { id: 'scan', path: '/mass-out', icon: 'scan', labelKey: 'massOut' },
    ],
  },
  {
    groupKey: 'workflow',
    items: [
      { id: 'requisition', path: '/requisitions', icon: 'requisition', labelKey: 'requisitions' },
    ],
  },
  {
    groupKey: 'masterData',
    items: [
      { id: 'item', path: '/items', icon: 'item', labelKey: 'items' },
      { id: 'warehouse', path: '/warehouses', icon: 'warehouse', labelKey: 'warehouses' },
    ],
  },
  {
    groupKey: 'reports',
    items: [{ id: 'reports', path: '/reports', icon: 'reports', labelKey: 'reports' }],
  },
  {
    groupKey: 'admin',
    items: [
      { id: 'roles', path: '/admin/roles', icon: 'roles', labelKey: 'roles' },
      { id: 'settings', path: '/admin/settings', icon: 'settings', labelKey: 'masterSettings' },
    ],
  },
];

export const NAV_ITEMS: NavItem[] = NAV.flatMap((g) => g.items);
