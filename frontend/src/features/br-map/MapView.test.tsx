import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { BASEMAP_PATH, MAP_COLORS, baseStyle, plainStyle } from './style/baseStyle';

const made = vi.hoisted(() => ({ styles: [] as unknown[], loaded: null as null | (() => void) }));
vi.mock('maplibre-gl', () => {
  class Map {
    constructor(opts: { style: unknown }) {
      made.styles.push(opts.style);
    }
    addControl() {}
    on(_e: string, fn: () => void) {
      made.loaded = fn;
    }
    remove() {}
  }
  return { Map, NavigationControl: class {}, addProtocol: vi.fn(), setWorkerUrl: vi.fn() };
});
vi.mock('maplibre-gl/dist/maplibre-gl.css', () => ({}));
vi.mock('pmtiles', () => ({
  Protocol: class {
    tile = vi.fn();
  },
}));

import MapView, { baseMapPresent } from './MapView';

beforeEach(() => {
  made.styles.length = 0;
});

describe('base map style', () => {
  it('reads the tiles from the same-origin pmtiles file and uses the BR colours', () => {
    const s = baseStyle();
    expect(s.sources.basemap).toMatchObject({ url: `pmtiles://${BASEMAP_PATH}` });
    // only same-origin addresses: the border file is served with the app
    const urls = JSON.stringify(s).match(/https?:\/\/[^"]+/g) ?? [];
    expect(urls.every((u) => u.startsWith(window.location.origin))).toBe(true);
    expect(s.sources.bangladesh).toMatchObject({ type: 'geojson' });
    const fills = Object.fromEntries(
      s.layers.map((l) => [l.id, (l as { paint?: Record<string, unknown> }).paint]),
    );
    expect(fills.earth?.['fill-color']).toBe(MAP_COLORS.land);
    expect(fills.water?.['fill-color']).toBe(MAP_COLORS.water);
    expect(fills.background?.['background-color']).toBe(MAP_COLORS.neighbours);
    expect(fills['bangladesh-fill']?.['fill-color']).toBe(MAP_COLORS.bangladesh);
    // the green country sits above the land and under the water, so rivers and sea stay on top
    const order = s.layers.map((l) => l.id);
    expect(order.indexOf('earth')).toBeLessThan(order.indexOf('bangladesh-fill'));
    expect(order.indexOf('bangladesh-fill')).toBeLessThan(order.indexOf('water'));
  });
  it('has a plain style with no source for when the file is missing', () => {
    expect(Object.keys(plainStyle().sources)).toEqual(['bangladesh']); // no tile source, only the country outline
  });
});

describe('MapView', () => {
  it('uses the base map when the file is served', async () => {
    server.use(
      http.get(
        BASEMAP_PATH,
        () =>
          new HttpResponse('x', {
            status: 206,
            headers: { 'content-type': 'application/octet-stream' },
          }),
      ),
    );
    expect(await baseMapPresent()).toBe(true);
    renderApp(<MapView />);
    await waitFor(() => expect(made.styles).toHaveLength(1));
    expect((made.styles[0] as { sources: object }).sources).toHaveProperty('basemap');
    expect(screen.queryByText(/bangladesh.pmtiles/)).toBeNull();
  });

  it('shows a friendly message and a plain background when the file is missing (404 or the SPA page)', async () => {
    server.use(http.get(BASEMAP_PATH, () => new HttpResponse(null, { status: 404 })));
    renderApp(<MapView />);
    await screen.findByText(/bangladesh.pmtiles/);
    expect(Object.keys((made.styles[0] as { sources: object }).sources)).toEqual(['bangladesh']);
    server.use(
      http.get(
        BASEMAP_PATH,
        () =>
          new HttpResponse('<html/>', { status: 200, headers: { 'content-type': 'text/html' } }),
      ),
    );
    expect(await baseMapPresent()).toBe(false);
  });
});
