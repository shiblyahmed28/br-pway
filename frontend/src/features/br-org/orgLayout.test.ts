import { describe, expect, it } from 'vitest';
import type { OfficeNode } from '@/api/brOrg';
import { contrastRatio } from '@/theme/contrast';
import { filterZone, layoutOrganogram, levelColor, readableOn, topNode } from './orgLayout';
import { fitView, printScale, startView, zoomAt } from './useViewport';

let n = 0;
function office(
  key: string,
  level_rank: number,
  children: OfficeNode[] = [],
  extra: Partial<OfficeNode> = {},
): OfficeNode {
  n += 1;
  return {
    key,
    display_code: key,
    level: `L${level_rank}`,
    level_rank,
    level_name_bn: `স্তর ${level_rank}`,
    level_name_en: `Level ${level_rank}`,
    band_color: '#EEEEEE',
    node_color: '#BBBBBB',
    parent: null,
    name_bn: key,
    name_en: key,
    status: 'LIVE',
    station_code: null,
    lat: null,
    lon: null,
    address: '',
    phone: '',
    email: '',
    sort: n,
    has_store: false,
    roles_count: 0,
    holders_count: 0,
    children,
    ...extra,
  };
}
const store = (key: string) => office(key, 5, [], { has_store: true });
const tree = () =>
  office('HQ', 1, [
    office('CE-E', 2, [
      office('DEN1', 3, [
        office('SUB-A', 4, [store('S1'), store('S2'), store('S3')]),
        office('SUB-B', 4, [store('S4')]),
      ]),
      office('DEN2', 3, []),
    ]),
    office('CE-W', 2, [office('DEN3', 3, [office('SUB-C', 4, [store('S5')])])]),
  ]);

const overlap = (a: { x: number; y: number; w: number; h: number }, b: typeof a) =>
  a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

describe('layoutOrganogram', () => {
  it('places every office once and no two boxes overlap', () => {
    const layout = layoutOrganogram([tree()]);
    expect(layout.nodes).toHaveLength(14);
    expect(new Set(layout.nodes.map((x) => x.key)).size).toBe(14);
    for (let i = 0; i < layout.nodes.length; i++) {
      for (let j = i + 1; j < layout.nodes.length; j++) {
        expect(
          overlap(layout.nodes[i]!, layout.nodes[j]!),
          `${layout.nodes[i]!.key} / ${layout.nodes[j]!.key}`,
        ).toBe(false);
      }
    }
  });

  it('keeps every box inside the canvas and in its own band', () => {
    const layout = layoutOrganogram([tree()]);
    for (const node of layout.nodes) {
      expect(node.x).toBeGreaterThanOrEqual(0);
      expect(node.x + node.w).toBeLessThanOrEqual(layout.width);
      const band = layout.bands.find((b) => b.rank === node.office.level_rank);
      expect(band).toBeDefined();
      expect(node.y).toBeGreaterThanOrEqual(band!.y);
      expect(node.y + node.h).toBeLessThanOrEqual(band!.y + band!.h);
    }
    expect(layout.bands.map((b) => b.rank)).toEqual([1, 2, 3, 4, 5]);
  });

  it('centres a parent over its children and stacks stores under their sub-division', () => {
    const layout = layoutOrganogram([tree()]);
    const at = (k: string) => layout.nodes.find((x) => x.key === k)!;
    const centre = (k: string) => at(k).x + at(k).w / 2;
    expect(centre('CE-E')).toBeCloseTo((centre('DEN1') + centre('DEN2')) / 2, 5);
    expect(centre('HQ')).toBeCloseTo((centre('CE-E') + centre('CE-W')) / 2, 5);
    expect(at('S1').stacked).toBe(true);
    expect(at('S2').y).toBeGreaterThan(at('S1').y);
    expect(at('S3').y).toBeGreaterThan(at('S2').y);
    expect(at('S1').x).toBeGreaterThan(at('SUB-A').x);
    const stack = layout.links.find((l) => l.kind === 'stack' && l.parent === 'SUB-A');
    expect(stack?.children).toEqual(['S1', 'S2', 'S3']);
    // the store band is tall enough for the longest stack
    const band = layout.bands.find((b) => b.rank === 5)!;
    expect(band.h).toBeGreaterThanOrEqual(3 * 64);
  });

  it('gives an office with no children its own column, so DEN2 does not sit on DEN1', () => {
    const layout = layoutOrganogram([tree()]);
    const den2 = layout.nodes.find((x) => x.key === 'DEN2')!;
    const den1 = layout.nodes.find((x) => x.key === 'DEN1')!;
    expect(den2.x).toBeGreaterThan(den1.x + den1.w);
  });

  it('handles an empty tree and a single branch (a scoped user)', () => {
    expect(layoutOrganogram([]).nodes).toEqual([]);
    const only = layoutOrganogram([office('SUB-A', 4, [store('S1')])]);
    expect(only.nodes.map((x) => x.key)).toEqual(['SUB-A', 'S1']);
    expect(only.bands.map((b) => b.rank)).toEqual([4, 5]);
  });
});

describe('filterZone', () => {
  it('keeps one zone under the top office, or everything', () => {
    const roots = [tree()];
    expect(filterZone(roots, 'all')).toBe(roots);
    const east = filterZone(roots, 'CE-E');
    expect(east[0]!.children.map((c) => c.key)).toEqual(['CE-E']);
    const layout = layoutOrganogram(east);
    expect(layout.nodes.some((x) => x.key === 'S5')).toBe(false);
    expect(layout.nodes.some((x) => x.key === 'S4')).toBe(true);
  });
});

describe('levelColor', () => {
  it('gives each level its own colour, and text on it can be read', () => {
    const colors = [1, 2, 3, 4, 5].map(levelColor);
    expect(new Set(colors).size).toBe(5);
    for (const c of colors) expect(contrastRatio(readableOn(c), c)).toBeGreaterThanOrEqual(4.5);
    expect(levelColor(9)).toBe(colors[4]);
  });

  it('does not take colours from the server, where the old green still is', () => {
    const [root] = layoutOrganogram([office('HQ', 1, [], { band_color: '#E3F4E6' })]).bands;
    expect(root?.color).not.toBe('#E3F4E6');
  });
});

describe('readableOn', () => {
  it('picks white on dark and ink on light backgrounds', () => {
    expect(readableOn('#0D3B66')).toBe('#FFFFFF');
    expect(readableOn('#BFE3FA')).toBe('#17212A');
    expect(readableOn('nonsense')).toBe('#17212A');
  });
});

describe('viewport maths', () => {
  it('zooming keeps the point under the cursor still', () => {
    const v = zoomAt({ scale: 1, x: 10, y: 20 }, 2, 100, 100);
    expect(v.scale).toBe(2);
    // the content point under (100,100) before: (100-10)/1 = 90; after: (100 - x)/2
    expect((100 - v.x) / v.scale).toBeCloseTo(90, 5);
    expect((100 - v.y) / v.scale).toBeCloseTo(80, 5);
  });
  it('clamps the zoom', () => {
    expect(zoomAt({ scale: 2.4, x: 0, y: 0 }, 10, 0, 0).scale).toBe(2.5);
    expect(zoomAt({ scale: 0.2, x: 0, y: 0 }, 0.01, 0, 0).scale).toBe(0.15);
  });
  it('takes the head office for the top, though the lowest offices are laid out first', () => {
    const { nodes } = layoutOrganogram([tree()]);
    expect(topNode(nodes)?.y).toBe(Math.min(...nodes.map((n) => n.y)));
    expect(topNode(nodes)).not.toBe(nodes[0]);
  });
  it('prints the whole chart on one sheet', () => {
    expect(printScale({ w: 3000, h: 800 })).toBeCloseTo(0.5, 5);
    expect(printScale({ w: 1000, h: 500 })).toBe(1);
  });
  it('fit shows the whole chart centred; start fits the height and centres the top office', () => {
    const fit = fitView({ w: 1000, h: 500 }, { w: 2000, h: 500 });
    expect(fit.scale).toBeCloseTo(0.5, 5);
    expect(fit.x).toBeCloseTo(0, 5);
    const start = startView({ w: 1000, h: 510 }, { w: 3000, h: 1000 }, 1500);
    expect(start.scale).toBeCloseTo(0.5, 5);
    expect(1500 * start.scale + start.x).toBeCloseTo(500, 5);
    expect(startView({ w: 1000, h: 510 }, { w: 3000, h: 1000 }, 100).x).toBe(0);
    const narrow = startView({ w: 1000, h: 1010 }, { w: 400, h: 1000 }, 200);
    expect(narrow.x).toBeCloseTo((1000 - 400 * narrow.scale) / 2, 5);
  });
});
