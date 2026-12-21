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
    expect(keys).toEqual(['dashboard', 'help']);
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
    expect(new Set(BR_MENU.map((e) => e.route)).size).toBe(BR_MENU.length);
  });
});
