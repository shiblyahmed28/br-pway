import type { OfficeNode } from '@/api/brOrg';
import { contrastRatio } from '@/theme/contrast';
import { BR_LEVEL_BANDS, BR_LEVEL_COLORS, BR_ORG_COLORS } from '@/theme/br/tokens';

/** Pure layout of the organogram (docs/mockup/theme.html `orgLayout`), driven by the office tree, not by fixed offices. */
export const COL_W = 150;
export const GAP = 12;
export const X0 = 86; // room for the vertical band labels
export const NODE_W = 128;
export const NODE_H = 50;
/** Room for a box with a name on two lines, its code and the number of people. */
export const STACK_STEP = 88;
export const BAND_PAD_TOP = 22;
const STORE_PAD = 18;

export interface LayoutNode {
  key: string;
  office: OfficeNode;
  x: number;
  y: number;
  w: number;
  h: number;
  /** An SSAE/WAY (an office with a store) drawn in a stack under its sub-division. */
  stacked: boolean;
}

/** `bus`: parent over its children with a horizontal bar. `stack`: children listed under the parent with elbows. */
export interface LayoutLink {
  kind: 'bus' | 'stack';
  parent: string;
  children: string[];
}

export interface LayoutBand {
  rank: number;
  levelName: { bn: string; en: string };
  color: string;
  labelColor: string;
  y: number;
  h: number;
}

export interface OrgLayout {
  nodes: LayoutNode[];
  links: LayoutLink[];
  bands: LayoutBand[];
  width: number;
  height: number;
}

const bandHeight = (rank: number, top: number, maxStack: number): number => {
  if (rank === top) return 110;
  if (maxStack > 0) return STORE_PAD * 2 + maxStack * STACK_STEP;
  return 96;
};

/** Keep only the top node's subtrees whose key is `zone` (e.g. `CE-E`); `all` or null keeps everything. */
export function filterZone(roots: OfficeNode[], zone: string | null): OfficeNode[] {
  if (!zone || zone === 'all') return roots;
  return roots.map((root) => ({
    ...root,
    children: root.children.filter((child) => child.key === zone),
  }));
}

export function layoutOrganogram(roots: OfficeNode[]): OrgLayout {
  const nodes: LayoutNode[] = [];
  const links: LayoutLink[] = [];
  const levels = new Map<number, LayoutBand>();
  const stackCount = new Map<number, number>(); // rank -> tallest stack drawn at that rank
  let col = 0;

  const flatten = (list: OfficeNode[], out: OfficeNode[] = []) => {
    for (const n of list) {
      out.push(n);
      flatten(n.children, out);
    }
    return out;
  };
  const all = flatten(roots);
  if (all.length === 0) return { nodes, links, bands: [], width: X0 + 20, height: 0 };
  const top = Math.min(...all.map((n) => n.level_rank));
  for (const n of all) {
    if (!levels.has(n.level_rank)) {
      levels.set(n.level_rank, {
        rank: n.level_rank,
        levelName: { bn: n.level_name_bn, en: n.level_name_en },
        color: BR_LEVEL_BANDS[n.level_rank % BR_LEVEL_BANDS.length] as string,
        labelColor: levelColor(n.level_rank),
        y: 0,
        h: 0,
      });
    }
  }
  for (const n of all) {
    const stack = n.children.filter((c) => c.has_store).length;
    if (stack > 0)
      stackCount.set(n.level_rank + 1, Math.max(stackCount.get(n.level_rank + 1) ?? 0, stack));
  }
  const ranks = [...levels.keys()].sort((a, b) => a - b);
  let y = 0;
  const bandY = new Map<number, number>();
  for (const rank of ranks) {
    const band = levels.get(rank) as LayoutBand;
    band.y = y;
    band.h = bandHeight(rank, top, stackCount.get(rank) ?? 0);
    bandY.set(rank, y);
    y += band.h;
  }

  const place = (
    n: OfficeNode,
    x: number,
    w = NODE_W,
    h = NODE_H,
    stacked = false,
    dy?: number,
  ) => {
    const ln: LayoutNode = {
      key: n.key,
      office: n,
      x,
      y: dy ?? (bandY.get(n.level_rank) as number) + BAND_PAD_TOP,
      w,
      h,
      stacked,
    };
    nodes.push(ln);
    return ln;
  };

  /** Lays `n` out and returns its box. A node with children is centred over them; a leaf takes one column. */
  const walk = (n: OfficeNode): LayoutNode => {
    const stores = n.children.filter((c) => c.has_store);
    const others = n.children.filter((c) => !c.has_store);
    if (stores.length > 0 && others.length === 0) {
      const x = X0 + col * (COL_W + GAP);
      const box = place(n, x);
      const kids = stores.map((s, i) =>
        place(
          s,
          x + 16,
          NODE_W - 8,
          NODE_H,
          true,
          (bandY.get(s.level_rank) as number) + STORE_PAD + i * STACK_STEP,
        ),
      );
      links.push({ kind: 'stack', parent: box.key, children: kids.map((k) => k.key) });
      col += 1;
      return box;
    }
    if (others.length === 0) {
      const box = place(n, X0 + col * (COL_W + GAP));
      col += 1;
      return box;
    }
    const kids = others.map(walk);
    const first = kids[0] as LayoutNode;
    const last = kids[kids.length - 1] as LayoutNode;
    const centre = (first.x + last.x) / 2;
    const isTop = n.level_rank === top;
    const w = isTop ? 190 : NODE_W;
    const box = place(n, centre + NODE_W / 2 - w / 2, w, isTop ? 44 : NODE_H);
    links.push({ kind: 'bus', parent: box.key, children: kids.map((k) => k.key) });
    return box;
  };

  roots.forEach(walk);
  return {
    nodes,
    links,
    bands: [...levels.values()],
    width: X0 + col * (COL_W + GAP) + 20,
    height: y,
  };
}

/** The colour of an office box by its level, 1 for the headquarters. */
export const levelColor = (rank: number): string =>
  BR_LEVEL_COLORS[Math.min(Math.max(rank, 1), BR_LEVEL_COLORS.length) - 1] as string;

/** The text colour, white or ink, that reads best on a background. */
export function readableOn(hex: string): string {
  const { onDark, onLight } = BR_ORG_COLORS;
  return contrastRatio(onDark, hex) > contrastRatio(onLight, hex) ? onDark : onLight;
}

/** The office at the top of the chart. The nodes come lowest first, so it is not the first of them. */
export function topNode<T extends { y: number }>(nodes: T[]): T | undefined {
  return nodes.reduce<T | undefined>((top, n) => (top && top.y <= n.y ? top : n), undefined);
}
