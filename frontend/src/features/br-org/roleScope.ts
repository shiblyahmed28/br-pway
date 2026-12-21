import type { OfficeNode } from '@/api/brOrg';
import { flattenOffices } from './officeTree';

/** Store keys (offices with a store) in the subtree of `key`, including `key` itself when it is a store. */
export function storesUnder(roots: OfficeNode[], key: string): string[] {
  const start = flattenOffices(roots).find((o) => o.key === key);
  return start
    ? flattenOffices([start])
        .filter((o) => o.has_store)
        .map((o) => o.key)
    : [];
}

/** The stores a role reaches before extras and excludes: its own office (SELF) or everything under it (SUBTREE). */
export function defaultReach(roots: OfficeNode[], office: string, mode: string): string[] {
  const under = storesUnder(roots, office);
  if (mode === 'SUBTREE') return under;
  return under.includes(office) ? [office] : [];
}

/** Turns the ticked stores into the `extra_offices` and `excluded_offices` the API stores. */
export function diffScope(
  defaults: string[],
  checked: string[],
): { extra_offices: string[]; excluded_offices: string[] } {
  const d = new Set(defaults);
  const c = new Set(checked);
  return {
    extra_offices: [...c].filter((k) => !d.has(k)).sort(),
    excluded_offices: [...d].filter((k) => !c.has(k)).sort(),
  };
}

/** The ticked stores for a role: its default reach, plus extras, minus excludes. */
export function checkedStores(defaults: string[], extra: string[], excluded: string[]): string[] {
  const out = new Set(defaults);
  extra.forEach((k) => out.add(k));
  excluded.forEach((k) => out.delete(k));
  return [...out].sort();
}
