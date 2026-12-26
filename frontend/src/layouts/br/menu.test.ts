import { describe, expect, it } from 'vitest';
import { BR_MENU, visibleMenu } from './menu';
import type { BrMenuEntry } from './menu';

const entry = (
  key: string,
  group: BrMenuEntry['group'],
  permission: string | null,
): BrMenuEntry => ({
  key,
  route: `/${key}`,
  icon: 'item',
  label_key: `menu.${key}`,
  permission,
  group,
});

describe('visibleMenu', () => {
  it('shows Dashboard and Help to everyone', () => {
    const keys = visibleMenu(() => false).flatMap((s) => s.entries.map((e) => e.key));
    expect(keys).toEqual(['dashboard', 'approvals', 'otp-preference', 'help']);
  });

  it('hides entries without the permission and drops empty groups', () => {
    const entries = [entry('a', 'daily', null), entry('b', 'admin', 'br.admin.view')];
    expect(visibleMenu(() => false, entries).map((s) => s.group)).toEqual(['daily']);
    expect(visibleMenu((p) => p === 'br.admin.view', entries).map((s) => s.group)).toEqual([
      'daily',
      'admin',
    ]);
  });

  it('keeps the mockup group order whatever the entry order', () => {
    const entries = [
      entry('x', 'help', null),
      entry('y', 'stock', null),
      entry('z', 'daily', null),
    ];
    expect(visibleMenu(() => true, entries).map((s) => s.group)).toEqual([
      'daily',
      'stock',
      'help',
    ]);
  });

  it('has unique keys and routes', () => {
    expect(new Set(BR_MENU.map((e) => e.key)).size).toBe(BR_MENU.length);
    // A read-only entry (`hideWith`) shares the route of the editing entry it is the twin of.
    const own = BR_MENU.filter((e) => !e.hideWith);
    expect(new Set(own.map((e) => e.route)).size).toBe(own.length);
  });
});

describe('organogram entries', () => {
  const keys = (can: (p: string) => boolean) =>
    visibleMenu(can).flatMap((s) => s.entries.map((e) => `${s.group}:${e.key}`));

  it('shows the editing entry under Administration to an admin and no read-only twin', () => {
    expect(keys((p) => ['br.org.view', 'br.org.manage'].includes(p))).toContain('admin:org');
    expect(keys((p) => ['br.org.view', 'br.org.manage'].includes(p))).not.toContain(
      'monitoring:org-view',
    );
  });

  it('shows the item list read-only to a keeper and the editing entry to the admin only', () => {
    expect(keys((p) => p === 'br.items.view')).toContain('stock:item-list');
    expect(keys((p) => p === 'br.items.view')).not.toContain('admin:item-master');
    expect(keys((p) => ['br.items.manage', 'br.items.view'].includes(p))).not.toContain(
      'stock:item-list',
    );
  });

  it('shows a read-only entry under Monitoring to a viewer', () => {
    expect(keys((p) => p === 'br.org.view')).toContain('monitoring:org-view');
    expect(keys((p) => p === 'br.org.view')).not.toContain('admin:org');
  });
});
