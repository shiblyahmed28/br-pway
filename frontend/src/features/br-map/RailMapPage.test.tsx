import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import i18n from '@/i18n';
import { meFixture, perm, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';

const fake = vi.hoisted(() => {
  const markers: { el: HTMLElement; lngLat?: number[]; offset?: number[] }[] = [];
  const state = {
    zoom: 5,
    sources: {} as Record<string, unknown>,
    layers: [] as string[],
    flown: null as unknown,
    jumped: null as unknown,
    ready: null as null | ((m: unknown) => void),
    handlers: {} as Record<string, (e?: unknown) => void>,
  };
  const map = {
    getSource: (id: string) => state.sources[id],
    addSource: (id: string, s: unknown) =>
      (state.sources[id] = { ...(s as object), setData: vi.fn() }),
    getLayer: (id: string) => (state.layers.includes(id) ? {} : undefined),
    addLayer: (l: { id: string }) => void state.layers.push(l.id),
    on: (e: string, a: unknown, b?: () => void) => {
      if (typeof a === 'function') state.handlers[e] = a as (e?: unknown) => void;
      else if (b) state.handlers[`${e}:${String(a)}`] = b;
    },
    once: (e: string, a: (e?: unknown) => void) => void (state.handlers[`${e}:once`] = a),
    off: vi.fn(),
    getZoom: () => state.zoom,
    getCanvas: () => ({ style: {} }),
    setLayoutProperty: vi.fn(),
    setPaintProperty: vi.fn(),
    setFilter: vi.fn(),
    queryRenderedFeatures: () => [],
    flyTo: (o: unknown) => (state.flown = o),
    jumpTo: (o: unknown) => (state.jumped = o),
    fitBounds: vi.fn(),
  };
  return { markers, state, map };
});
vi.mock('./MapView', () => ({
  default: ({ onReady }: { onReady: (m: unknown) => void }) => {
    fake.state.ready = onReady;
    return <div data-testid="fake-map" />;
  },
}));
vi.mock('maplibre-gl', () => ({
  Marker: class {
    rec: { el: HTMLElement; lngLat?: number[]; offset?: number[] };
    constructor(o: { element: HTMLElement; offset?: number[] }) {
      this.rec = { el: o.element, offset: o.offset };
      fake.markers.push(this.rec);
    }
    setLngLat(l: number[]) {
      this.rec.lngLat = l;
      return this;
    }
    addTo() {
      return this;
    }
    remove() {}
  },
}));

import RailMapPage from './RailMapPage';

const pt = (props: Record<string, unknown>, c: [number, number]) => ({
  type: 'Feature',
  geometry: { type: 'Point', coordinates: c },
  properties: props,
});
const line = (id: string, office: string) => ({
  type: 'Feature',
  geometry: {
    type: 'LineString',
    coordinates: [
      [91, 23],
      [91.2, 23.1],
    ],
  },
  properties: { id, office, gauge: 'BG', track: 'D' },
});
const layers: Record<string, unknown[]> = {
  lines: [],
  segments: [line('s1', 'SSAE/WAY-CML')],
  stations: [
    pt(
      { id: 'st1', code: 'AKA', name_en: 'Akhaura', name_bn: 'আখাউড়া', type: 'TERMINAL' },
      [91.2, 23.9],
    ),
    pt(
      { id: 'st2', code: 'LKM', name_en: 'Laksam', name_bn: 'লাকসাম', type: 'REGULAR' },
      [91.1, 23.2],
    ),
  ],
  offices: [
    pt(
      {
        id: 'o1',
        key: 'SSAE/WAY-CML',
        code: 'CML',
        name_en: 'Cumilla',
        name_bn: 'কুমিল্লা',
        level: 'SSAEWAY',
        in_scope: false,
      },
      [91.1, 23.4],
    ),
    pt(
      {
        id: 'o2',
        key: 'SSAE/WAY-LKM',
        code: 'LKM',
        name_en: 'Laksam',
        name_bn: 'লাকসাম',
        level: 'SSAEWAY',
        in_scope: true,
      },
      [91.1, 23.2],
    ),
  ],
  places: [],
};

function serve(extra: Record<string, unknown> = {}) {
  server.use(
    http.get('*/api/v1/br/map/layers/:kind', ({ params }) =>
      HttpResponse.json({
        type: 'FeatureCollection',
        features: layers[String(params.kind).replace('.geojson', '')] ?? [],
      }),
    ),
    http.get('*/api/v1/br/map/config/', () =>
      HttpResponse.json({
        label_min_zoom: { major: 6, junction: 8, all: 10 },
        default_view: 'bangladesh',
      }),
    ),
    http.get('*/api/v1/br/map/offices/:id/', ({ params }) =>
      HttpResponse.json(
        params.id === 'o2'
          ? {
              kind: 'office',
              id: 'o2',
              name_en: 'Laksam',
              level: 'SSAEWAY',
              in_scope: true,
              kpi: {
                value: 2500000,
                items: 12,
                below_reorder: 3,
                out_of_stock: 0,
                return_status: '',
              },
              holders: [
                {
                  post: 'SK',
                  role: 'SK-LKM',
                  name_en: 'Rafiq',
                  name_bn: 'রফিক',
                  mobile: '01711000000',
                  email: null,
                  user_id: 'u9',
                },
              ],
              gangs: [],
              ...extra,
            }
          : {
              kind: 'office',
              id: 'o1',
              name_en: 'Cumilla',
              level: 'SSAEWAY',
              in_scope: false,
              holders: [
                {
                  post: 'SSAE',
                  role: 'SSAE-CML',
                  name_en: 'Karim',
                  name_bn: 'করিম',
                  mobile: '01811000000',
                  email: null,
                  user_id: 'u8',
                },
              ],
              gangs: [],
            },
      ),
    ),
    http.get('*/api/v1/br/map/segments/:id/', () =>
      HttpResponse.json({
        kind: 'segment',
        id: 's1',
        line: { code: 'L01', name_en: 'Dhaka–Chattogram', name_bn: 'ঢাকা–চট্টগ্রাম' },
        gauge: 'BG',
        track: 'D',
        traction: 'Diesel',
        mps_kmh: 100,
        length_km: 42.5,
        km_from: 10,
        km_to: 52.5,
        from_station: 'DA',
        to_station: 'TJN',
        stations: ['DA', 'TJN'],
        responsible: {
          office: 'SSAE/WAY-CML',
          gangs: [3],
          chain: [
            {
              office: 'SSAE/WAY-CML',
              level: 'SSAEWAY',
              name_en: 'Cumilla',
              name_bn: 'কুমিল্লা',
              holders: [
                {
                  post: 'SSAE',
                  role: 'SSAE-CML',
                  name_en: 'Karim',
                  name_bn: 'করিম',
                  mobile: '01811000000',
                  email: null,
                  user_id: 'u8',
                },
              ],
            },
          ],
        },
        attachments: [],
      }),
    ),
  );
}

beforeEach(async () => {
  fake.markers.length = 0;
  fake.state.sources = {};
  fake.state.layers = [];
  fake.state.zoom = 5;
  fake.state.jumped = null;
  fake.state.flown = null;
  await act(() => i18n.changeLanguage('en'));
  serveMe(meFixture({ permissions: [perm('br.map.view')] }));
  serve();
});

async function mount() {
  const view = renderApp(<RailMapPage />);
  await screen.findByTestId('fake-map');
  await act(async () => fake.state.ready?.(fake.map));
  await waitFor(() => expect(fake.state.layers).toContain('seg-line'));
  return view;
}

describe('RailMapPage', () => {
  it('keeps the country view when default_view is `bangladesh`', async () => {
    await mount();
    expect(fake.state.jumped).toBeNull();
  });

  it('opens at the place the setting default_view names', async () => {
    server.use(
      http.get('*/api/v1/br/map/config/', () =>
        HttpResponse.json({
          label_min_zoom: { major: 6, junction: 8, all: 10 },
          default_view: '91.2,23.5,8',
        }),
      ),
    );
    await mount();
    await waitFor(() => expect(fake.state.jumped).toEqual({ center: [91.2, 23.5], zoom: 8 }));
  });

  it('adds the track, station and place sources and the gauge, double-line and selection layers', async () => {
    await mount();
    expect(Object.keys(fake.state.sources).sort()).toEqual(['places', 'segments', 'stations']);
    expect(fake.state.layers).toEqual(
      expect.arrayContaining(['seg-case', 'seg-line', 'seg-double', 'seg-selected', 'st-circle']),
    );
  });

  it('shows station names by zoom and hides them below the setting', async () => {
    await mount();
    const aka = () => fake.markers.find((m) => m.el.textContent === 'Akhaura')!.el;
    await waitFor(() => expect(aka().style.display).toBe('none')); // zoom 5 < major 6
    fake.state.zoom = 6;
    await act(async () => fake.state.handlers.zoom?.());
    expect(aka().style.display).toBe('');
    const lak = fake.markers.find((m) => m.el.textContent === 'Laksam')!.el;
    expect(lak.style.display).toBe('none'); // a regular halt needs zoom 10
    fake.state.zoom = 10;
    await act(async () => fake.state.handlers.zoom?.());
    expect(lak.style.display).toBe('');
  });

  it('turns a layer off and puts the markers away', async () => {
    const user = userEvent.setup();
    await mount();
    const pins = () => fake.markers.filter((m) => m.el.className.includes('br-map-office'));
    expect(pins()).toHaveLength(2);
    await user.click(screen.getByRole('checkbox', { name: 'SSAE/WAY offices' }));
    await waitFor(() => expect(pins().every((m) => m.el.style.display === 'none')).toBe(true));
  });

  // BUG-236
  it('goes to a place that was searched before the map had loaded', async () => {
    const user = userEvent.setup();
    renderApp(<RailMapPage />);
    await screen.findByTestId('fake-map');
    await user.type(screen.getByRole('textbox', { name: 'Search' }), 'আখা');
    await screen.findByRole('button', { name: /Akhaura.*Station/ });
    await user.keyboard('{Enter}');
    expect(fake.state.flown).toBeNull();
    await act(async () => fake.state.ready?.(fake.map));
    await waitFor(() => expect(fake.state.flown).toMatchObject({ center: [91.2, 23.9], zoom: 9 }));
  });

  it('finds a station by Bangla name, flies there and opens its panel', async () => {
    server.use(
      http.get('*/api/v1/br/map/stations/:code/', () =>
        HttpResponse.json({
          kind: 'station',
          id: 'st1',
          code: 'AKA',
          name_en: 'Akhaura',
          name_bn: 'আখাউড়া',
          type: 'TERMINAL',
          lines: ['L05'],
          responsible: null,
          attachments: [],
        }),
      ),
    );
    const user = userEvent.setup();
    await mount();
    await user.type(screen.getByRole('textbox', { name: 'Search' }), 'আখা');
    await screen.findByRole('button', { name: /Akhaura.*Station/ }); // a station and its store look apart
    await user.keyboard('{Enter}'); // takes the first match
    expect(fake.state.flown).toMatchObject({ center: [91.2, 23.9] });
    const panel = await screen.findByRole('complementary', { name: 'Details' });
    expect(await within(panel).findByText('Terminal / border')).toBeInTheDocument();
  });

  it('fans out offices that share one point and fits the country on the button', async () => {
    const user = userEvent.setup();
    const saved = layers.offices ?? [];
    layers.offices = [
      pt({ id: 'a', code: 'D1', name_en: 'DEN1', level: 'DIV', in_scope: true }, [90.4, 23.7]),
      pt({ id: 'b', code: 'D2', name_en: 'DEN2', level: 'DIV', in_scope: true }, [90.4, 23.7]),
      pt({ id: 'c', code: 'D3', name_en: 'DEN3', level: 'DIV', in_scope: true }, [90.4, 23.7]),
    ];
    try {
      await mount();
      const x = (n: string) => fake.markers.find((m) => m.el.title === n)!.offset![0];
      expect([x('DEN1'), x('DEN2'), x('DEN3')]).toEqual([-20, 0, 20]); // side by side, centred on the point
      expect(screen.getByText('Headquarters')).toBeInTheDocument(); // the legend names every office symbol
      await user.click(screen.getByRole('button', { name: 'Fit Bangladesh' }));
      expect(fake.map.fitBounds).toHaveBeenCalled();
    } finally {
      layers.offices = saved;
    }
  });

  it('opens an office in scope with its numbers and phone link, an office out of scope without them', async () => {
    const user = userEvent.setup();
    await mount();
    const pin = (n: string) => fake.markers.find((m) => m.el.title === n)!.el;
    await act(async () => pin('Laksam').click());
    const panel = await screen.findByRole('complementary', { name: 'Details' });
    expect(await within(panel).findByText('Stock value')).toBeInTheDocument();
    expect(within(panel).getByRole('link', { name: 'Call Rafiq' })).toHaveAttribute(
      'href',
      'tel:01711000000',
    );
    await user.click(within(panel).getByRole('button', { name: 'Close' }));
    await act(async () => pin('Cumilla').click());
    const other = await screen.findByRole('complementary', { name: 'Details' });
    expect(await within(other).findByText(/outside your scope/)).toBeInTheDocument();
    expect(within(other).queryByText('Stock value')).toBeNull();
    expect(within(other).getByRole('link', { name: 'Call Karim' })).toHaveAttribute(
      'href',
      'tel:01811000000',
    );
  });

  it('opens a track with gauge, length, chainage and the responsible people; edit only with br.map.edit', async () => {
    await mount();
    await act(async () =>
      fake.state.handlers['click:seg-hit']?.({
        point: {},
        features: [{ properties: { id: 's1' } }],
      } as never),
    );
    const panel = await screen.findByRole('complementary', { name: 'Details' });
    expect(await within(panel).findByText('Broad gauge')).toBeInTheDocument();
    expect(within(panel).getByText('Double line')).toBeInTheDocument();
    expect(within(panel).getByText('10.0 – 52.5 km')).toBeInTheDocument();
    expect(within(panel).getByText('Karim')).toBeInTheDocument();
    expect(within(panel).queryByRole('button', { name: 'Edit' })).toBeNull();
  });

  it('offers the edit button to a person with br.map.edit', async () => {
    serveMe(meFixture({ permissions: [perm('br.map.view'), perm('br.map.edit')] }));
    await mount();
    await act(async () =>
      fake.state.handlers['click:seg-hit']?.({
        point: {},
        features: [{ properties: { id: 's1' } }],
      } as never),
    );
    expect(await screen.findByRole('button', { name: 'Edit' })).toBeEnabled();
  });

  it('"Add place" waits for a click on the map, then opens the form at that point', async () => {
    serveMe(meFixture({ permissions: [perm('br.map.view'), perm('br.map.edit')] }));
    await mount();
    await userEvent.click(await screen.findByRole('button', { name: 'Add place' }));
    expect(
      await screen.findByRole('button', { name: 'Click a point on the map…' }),
    ).toBeInTheDocument();
    await act(async () =>
      fake.state.handlers['click:once']?.({ lngLat: { lat: 23.5, lng: 91.2 } }),
    );
    expect(await screen.findByRole('dialog')).toBeInTheDocument(); // the edit drawer, in create mode
    expect(screen.queryByRole('button', { name: 'Click a point on the map…' })).toBeNull();
  });
});
