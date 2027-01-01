import { BR_TOKENS } from '@/theme/br';
import type { LabelZoom, MapCollection, MapFeature } from '@/api/brMap';

export const GAUGE_COLOR: Record<string, string> = {
  BG: BR_TOKENS.gaugeBroad,
  MG: BR_TOKENS.gaugeMetre,
  DG: BR_TOKENS.gaugeDual,
};
/** The colours of the jurisdiction mode, one per SSAE/WAY in turn. */
export const JURIS_PALETTE = [
  BR_TOKENS.loco,
  BR_TOKENS.rail,
  BR_TOKENS.yelD,
  BR_TOKENS.issued,
  BR_TOKENS.mut,
  BR_TOKENS.red,
  BR_TOKENS.ink,
  BR_TOKENS.yel,
];
export const OFFICE_COLOR: Record<string, string> = {
  HQ: BR_TOKENS.loco,
  ZONE: BR_TOKENS.loco,
  DIV: BR_TOKENS.loco,
  SUBDIV: BR_TOKENS.mut,
  SSAEWAY: BR_TOKENS.rail,
};
/** An SSAE/WAY shows the colour of its zone, the same as in the charts (docs/KPI.md). Other levels keep theirs. */
export const ZONE_COLOR: Record<string, string> = {
  'CE-E': BR_TOKENS.yelD,
  'CE-W': BR_TOKENS.rail,
};
export function officeColor(level: string, zone: string): string {
  return (level === 'SSAEWAY' && ZONE_COLOR[zone]) || OFFICE_COLOR[level] || BR_TOKENS.mut;
}

/** Marker shape of an office level (mockup): star HQ, square division, diamond sub-division, pin SSAE/WAY. */
export const OFFICE_SHAPE: Record<string, 'star' | 'square' | 'diamond' | 'pin'> = {
  HQ: 'star',
  ZONE: 'square',
  DIV: 'square',
  SUBDIV: 'diamond',
  SSAEWAY: 'pin',
};

export const text = (v: unknown): string => (typeof v === 'string' ? v : '');
export const name = (p: Record<string, unknown>, lang: string): string =>
  (lang === 'bn' ? text(p.name_bn) : text(p.name_en)) || text(p.name_en) || text(p.name_bn);

/** Give each segment the colour of its store, for the jurisdiction mode. */
export function withJurisdictionColors(segments: MapCollection): MapCollection {
  const order: string[] = [];
  return {
    ...segments,
    features: segments.features.map((f) => {
      const office = text(f.properties.office);
      if (office && !order.includes(office)) order.push(office);
      const i = Math.max(order.indexOf(office), 0);
      return {
        ...f,
        properties: { ...f.properties, jcolor: JURIS_PALETTE[i % JURIS_PALETTE.length] },
      };
    }),
  };
}

/** Labels by zoom (settings `br.map.label_min_zoom`): terminals from `major`, junctions from `junction`, the rest from `all`. */
export function labelVisible(type: string, zoom: number, z: LabelZoom): boolean {
  if (type === 'TERMINAL') return zoom >= z.major;
  if (type === 'JUNCTION') return zoom >= z.junction;
  return zoom >= z.all;
}

export interface SearchHit {
  kind: 'stations' | 'offices';
  id: string;
  label: string;
  code: string;
  /** Office level: a store and its sub-division often share name and code. Empty for a station. */
  level: string;
  lon: number;
  lat: number;
}
/** Stations and offices by name (bn or en) or code, at most `limit` hits. */
export function searchFeatures(
  stations: MapFeature[],
  offices: MapFeature[],
  query: string,
  lang: string,
  limit = 8,
): SearchHit[] {
  const q = query.trim().toLowerCase();
  if (!q) return [];
  const hit = (kind: SearchHit['kind'], f: MapFeature): SearchHit | null => {
    const p = f.properties;
    const hay = `${text(p.name_bn)} ${text(p.name_en)} ${text(p.code)}`.toLowerCase();
    if (!hay.includes(q) || f.geometry.type !== 'Point') return null;
    const [lon, lat] = f.geometry.coordinates;
    return {
      kind,
      id: kind === 'stations' ? text(p.code) : text(p.id),
      label: name(p, lang),
      code: text(p.code),
      level: kind === 'offices' ? text(p.level) : '',
      lon,
      lat,
    };
  };
  const out: SearchHit[] = [];
  for (const [kind, list] of [
    ['offices', offices],
    ['stations', stations],
  ] as const)
    for (const f of list) {
      const h = hit(kind, f);
      if (h) out.push(h);
    }
  return out.slice(0, limit);
}
