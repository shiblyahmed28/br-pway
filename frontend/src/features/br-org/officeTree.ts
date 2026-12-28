import type { OfficeNode } from '@/api/brOrg';

export function flattenOffices(roots: OfficeNode[], out: OfficeNode[] = []): OfficeNode[] {
  for (const n of roots) {
    out.push(n);
    flattenOffices(n.children, out);
  }
  return out;
}

/** An office in a list. The level is said, as Cumilla (CML) is a store and also the AEN/SAEN office above it. */
export function officeLabel(
  o: Pick<OfficeNode, 'name_bn' | 'name_en' | 'display_code' | 'level_name_bn' | 'level_name_en'>,
  bn: boolean,
): string {
  return `${bn ? o.name_bn : o.name_en} (${o.display_code}) · ${bn ? o.level_name_bn : o.level_name_en}`;
}

export interface LevelInfo {
  code: string;
  rank: number;
  name_bn: string;
  name_en: string;
}

/** The levels present in the tree, top first. */
export function levelsOf(roots: OfficeNode[]): LevelInfo[] {
  const seen = new Map<string, LevelInfo>();
  for (const o of flattenOffices(roots)) {
    if (!seen.has(o.level)) {
      seen.set(o.level, {
        code: o.level,
        rank: o.level_rank,
        name_bn: o.level_name_bn,
        name_en: o.level_name_en,
      });
    }
  }
  return [...seen.values()].sort((a, b) => a.rank - b.rank);
}

type StoreState = 'LIVE' | 'PREPARING' | 'PROPOSED';

/** Counts of SSAE/WAY stores by state (the legend). A closed store is not counted. */
export function storeCounts(roots: OfficeNode[]): Record<StoreState, number> {
  const counts = { LIVE: 0, PREPARING: 0, PROPOSED: 0 };
  for (const o of flattenOffices(roots)) {
    if (o.has_store && o.status !== 'CLOSED') counts[o.status] += 1;
  }
  return counts;
}
