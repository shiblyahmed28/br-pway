import { describe, expect, it } from 'vitest';
import type { MapCollection, MapFeature } from '@/api/brMap';
import {
  JURIS_PALETTE,
  OFFICE_COLOR,
  ZONE_COLOR,
  labelVisible,
  officeColor,
  searchFeatures,
  withJurisdictionColors,
} from './mapLogic';

const pt = (props: Record<string, unknown>, lon = 91, lat = 23): MapFeature => ({
  type: 'Feature',
  geometry: { type: 'Point', coordinates: [lon, lat] },
  properties: { id: 'x', ...props },
});
const Z = { major: 6, junction: 8, all: 10 };

describe('labels by zoom', () => {
  it('shows terminals from major, junctions from junction and the rest from all', () => {
    expect(labelVisible('TERMINAL', 5.9, Z)).toBe(false);
    expect(labelVisible('TERMINAL', 6, Z)).toBe(true);
    expect(labelVisible('JUNCTION', 7, Z)).toBe(false);
    expect(labelVisible('JUNCTION', 8, Z)).toBe(true);
    expect(labelVisible('REGULAR', 9.9, Z)).toBe(false);
    expect(labelVisible('REGULAR', 10, Z)).toBe(true);
  });
});

describe('search', () => {
  const stations = [
    pt({ code: 'AKA', name_en: 'Akhaura', name_bn: 'আখাউড়া' }),
    pt({ code: 'CML', name_en: 'Cumilla', name_bn: 'কুমিল্লা' }),
  ];
  const offices = [
    pt({ id: 'o1', code: 'CML', name_en: 'Cumilla', name_bn: 'কুমিল্লা', level: 'SSAEWAY' }),
  ];
  it('finds by English or Bangla name and by code, offices first', () => {
    expect(searchFeatures(stations, offices, 'akh', 'en').map((h) => h.id)).toEqual(['AKA']);
    expect(searchFeatures(stations, offices, 'কুমিল্লা', 'bn').map((h) => h.kind)).toEqual([
      'offices',
      'stations',
    ]);
    expect(searchFeatures(stations, offices, 'cml', 'en')).toHaveLength(2);
  });
  it('tells a store from the sub-division of the same name', () => {
    const same = ['SSAEWAY', 'SUBDIV'].map((level) =>
      pt({ name_en: 'Cumilla', code: 'CML', level }),
    );
    const hits = searchFeatures([], same, 'cumilla', 'en');
    expect(hits.map((h) => h.level)).toEqual(['SSAEWAY', 'SUBDIV']);
  });
  it('is empty for a blank query and for no match, and respects the limit', () => {
    expect(searchFeatures(stations, offices, '  ', 'en')).toEqual([]);
    expect(searchFeatures(stations, offices, 'zzz', 'en')).toEqual([]);
    expect(searchFeatures(stations, offices, 'cml', 'en', 1)).toHaveLength(1);
  });
});

describe('jurisdiction colours', () => {
  it('gives one colour per store, the same for its segments, cycling the palette', () => {
    const seg = (office: string): MapFeature => ({
      type: 'Feature',
      geometry: {
        type: 'LineString',
        coordinates: [
          [0, 0],
          [1, 1],
        ],
      },
      properties: { id: office, office },
    });
    const data: MapCollection = { type: 'FeatureCollection', features: ['A', 'B', 'A'].map(seg) };
    const c = withJurisdictionColors(data).features.map((f) => f.properties.jcolor);
    expect(c[0]).toBe(JURIS_PALETTE[0]);
    expect(c[1]).toBe(JURIS_PALETTE[1]);
    expect(c[2]).toBe(c[0]);
    const many: MapCollection = {
      type: 'FeatureCollection',
      features: Array.from({ length: JURIS_PALETTE.length + 1 }, (_, i) => seg(`O${i}`)),
    };
    const last = withJurisdictionColors(many).features.at(-1);
    expect(last?.properties.jcolor).toBe(JURIS_PALETTE[0]);
  });
});

describe('office colours by zone', () => {
  it('colours an SSAE/WAY by its zone and keeps the other levels as they were', () => {
    expect(officeColor('SSAEWAY', 'CE-E')).toBe(ZONE_COLOR['CE-E']);
    expect(officeColor('SSAEWAY', 'CE-W')).toBe(ZONE_COLOR['CE-W']);
    expect(ZONE_COLOR['CE-E']).not.toBe(ZONE_COLOR['CE-W']);
    expect(officeColor('SSAEWAY', '')).toBe(OFFICE_COLOR.SSAEWAY); // a store with no zone keeps the green
    expect(officeColor('DIV', 'CE-W')).toBe(OFFICE_COLOR.DIV);
  });
});
