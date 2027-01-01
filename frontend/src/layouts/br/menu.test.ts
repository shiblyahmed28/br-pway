import { describe, expect, it } from 'vitest';
import { BR_MENU, isHere, visibleMenu } from './menu';
import type { BrMenuEntry } from './menu';

const entry = (
  key: string,
  group: BrMenuEntry['group'],
  permission: string | null,
): BrMenuEntry => ({ key, route: `/${key}`, label_key: `menu.${key}`, permission, group });
const keys = (can: (p: string) => boolean) =>
  visibleMenu(can).flatMap((s) => s.entries.map((e) => `${s.group}:${e.key}`));

describe('visibleMenu', () => {
  it('shows home, approvals and the own pages to everyone', () => {
    expect(keys(() => false)).toEqual([
      'row:dashboard',
      'row:approvals',
      'person:otp-preference',
      'person:help',
    ]);
  });

  it('hides entries without the permission and drops empty groups', () => {
    const entries = [entry('a', 'row', null), entry('b', 'admin', 'br.admin.view')];
    expect(visibleMenu(() => false, entries).map((s) => s.group)).toEqual(['row']);
    expect(visibleMenu((p) => p === 'br.admin.view', entries).map((s) => s.group)).toEqual([
      'row',
      'admin',
    ]);
  });

  it('puts the words of a store in the order of the mockup', () => {
    const row = visibleMenu(() => true).find((s) => s.group === 'row')?.entries ?? [];
    const seen = row.map((e) => e.key).filter((k) => !k.startsWith('transfer-'));
    expect(seen).toEqual(
      (
        'dashboard approvals direct-out requisitions stock-in transfer stock monthly returns damage ' +
        'purchase audit reports map'
      ).split(' '),
    );
  });

  it('has unique keys and routes', () => {
    expect(new Set(BR_MENU.map((e) => e.key)).size).toBe(BR_MENU.length);
    // A read-only entry (`hideWith`) shares the route of the editing entry it is the twin of.
    const own = BR_MENU.filter((e) => !e.hideWith);
    expect(new Set(own.map((e) => e.route)).size).toBe(own.length);
  });
});

describe('isHere', () => {
  const at = (pathname: string, search = '') => ({ pathname, search });
  const of = (key: string) => BR_MENU.find((e) => e.key === key) as BrMenuEntry;

  it('marks a word on its page and the pages under it, not on a page that only starts alike', () => {
    expect(isHere(of('stock'), at('/br/stock'))).toBe(true);
    expect(isHere(of('requisitions'), at('/br/requisitions/12'))).toBe(true);
    expect(isHere(of('stock'), at('/br/stock-in'))).toBe(false);
  });

  it('marks damage alone on its tab, and returns on the other tabs', () => {
    expect(isHere(of('damage'), at('/br/returns', '?tab=damage'))).toBe(true);
    expect(isHere(of('returns'), at('/br/returns', '?tab=damage'))).toBe(false);
    expect(isHere(of('returns'), at('/br/returns', '?tab=issue'))).toBe(true);
    expect(isHere(of('damage'), at('/br/returns'))).toBe(false);
  });
});

describe('an entry for editing and its read-only twin', () => {
  it('shows the editing entry of the organogram to an admin and no twin', () => {
    const admin = keys((p) => ['br.org.view', 'br.org.manage'].includes(p));
    expect(admin).toContain('admin:org');
    expect(admin).not.toContain('more:org-view');
  });

  it('shows the item list read-only to a keeper and the editing entry to the admin only', () => {
    expect(keys((p) => p === 'br.items.view')).toContain('more:item-list');
    expect(keys((p) => p === 'br.items.view')).not.toContain('admin:item-master');
    expect(keys((p) => ['br.items.manage', 'br.items.view'].includes(p))).not.toContain(
      'more:item-list',
    );
  });

  it('shows the organogram read-only to a viewer', () => {
    expect(keys((p) => p === 'br.org.view')).toContain('more:org-view');
    expect(keys((p) => p === 'br.org.view')).not.toContain('admin:org');
  });
});
