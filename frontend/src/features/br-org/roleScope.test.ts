import { describe, expect, it } from 'vitest';
import type { OfficeNode } from '@/api/brOrg';
import type { PermissionDef } from '@/api/rbac';
import { buildMatrix, toggleCode } from './permMatrix';
import { checkedStores, defaultReach, diffScope, storesUnder } from './roleScope';

const o = (key: string, children: OfficeNode[] = [], store = false): OfficeNode =>
  ({ key, has_store: store, children }) as OfficeNode;
const tree = [
  o('HQ', [o('SUB-A', [o('S1', [], true), o('S2', [], true)]), o('SUB-B', [o('S3', [], true)])]),
];

describe('role scope', () => {
  it('lists the stores under an office', () => {
    expect(storesUnder(tree, 'SUB-A')).toEqual(['S1', 'S2']);
    expect(storesUnder(tree, 'HQ')).toEqual(['S1', 'S2', 'S3']);
    expect(storesUnder(tree, 'nope')).toEqual([]);
  });

  it('SELF reaches only its own store, SUBTREE everything under it', () => {
    expect(defaultReach(tree, 'S1', 'SELF')).toEqual(['S1']);
    expect(defaultReach(tree, 'SUB-A', 'SELF')).toEqual([]);
    expect(defaultReach(tree, 'SUB-A', 'SUBTREE')).toEqual(['S1', 'S2']);
  });

  it('turns ticked stores into extras and excludes, and back', () => {
    const defaults = ['S1', 'S2'];
    expect(diffScope(defaults, ['S2', 'S3'])).toEqual({
      extra_offices: ['S3'],
      excluded_offices: ['S1'],
    });
    expect(diffScope(defaults, ['S1', 'S2'])).toEqual({ extra_offices: [], excluded_offices: [] });
    expect(checkedStores(defaults, ['S3'], ['S1'])).toEqual(['S2', 'S3']);
  });
});

const def = (code: string, module = 'inventory'): PermissionDef => ({
  code,
  module,
  name_en: code,
  name_bn: code,
  is_sensitive: false,
});

describe('permission matrix', () => {
  it('groups codes by module and resource, with view/create/approve cells and the rest as other', () => {
    const groups = buildMatrix([
      def('inventory.stock.view'),
      def('inventory.stock.create'),
      def('inventory.stock.export'),
      def('inventory.transfer.approve'),
      def('br.org.view', 'br_org'),
    ]);
    expect(groups.map((g) => g.module)).toEqual(['br_org', 'inventory']);
    const inv = groups[1]!.rows;
    expect(inv.map((r) => r.resource)).toEqual(['inventory.stock', 'inventory.transfer']);
    expect(inv[0]!.cells.view?.code).toBe('inventory.stock.view');
    expect(inv[0]!.cells.create?.code).toBe('inventory.stock.create');
    expect(inv[0]!.cells.approve).toBeUndefined();
    expect(inv[0]!.other.map((d) => d.code)).toEqual(['inventory.stock.export']);
    expect(inv[1]!.cells.approve?.code).toBe('inventory.transfer.approve');
  });

  it('toggles a code without duplicates', () => {
    expect(toggleCode(['a'], 'b', true)).toEqual(['a', 'b']);
    expect(toggleCode(['a', 'b'], 'b', true)).toEqual(['a', 'b']);
    expect(toggleCode(['a', 'b'], 'a', false)).toEqual(['b']);
  });
});
