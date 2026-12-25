import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { MapDetail } from '@/api/brMap';
import i18n from '@/i18n';
import { meFixture, perm, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import EditDrawer from './EditDrawer';

const station: MapDetail = {
  kind: 'station',
  id: 'st1',
  code: 'CML',
  name_bn: 'কুমিল্লা',
  name_en: 'Cumilla',
  type: 'REGULAR',
  platforms: 2,
  zone: '',
  address: '',
  details_bn: '',
  details_en: '',
};
const segment: MapDetail = {
  kind: 'segment',
  id: 'sg1',
  line: { code: 'L01', name_bn: 'ঢাকা', name_en: 'Dhaka' },
  gauge: 'BG',
  track: 'D',
  traction: 'Diesel',
  mps_kmh: 100,
};

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
  serveMe(meFixture({ permissions: [perm('br.map.view'), perm('br.map.edit')] }));
});

describe('EditDrawer', () => {
  it('sends only the station details, then reports the saved record', async () => {
    const sent: unknown[] = [];
    server.use(
      http.patch('*/api/v1/br/map/stations/CML/', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({ ...station, platforms: 4 });
      }),
    );
    const saved = vi.fn();
    const user = userEvent.setup();
    renderApp(
      <EditDrawer
        target={{ mode: 'edit', kind: 'stations', id: 'CML', detail: station }}
        onClose={vi.fn()}
        onSaved={saved}
      />,
    );
    const platforms = await screen.findByRole('spinbutton', { name: 'Platforms' });
    await user.clear(platforms);
    await user.type(platforms, '4');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(saved).toHaveBeenCalledWith('stations', 'CML'));
    expect(sent[0]).toMatchObject({ platforms: 4, name_en: 'Cumilla', type: 'REGULAR' });
    expect(sent[0]).not.toHaveProperty('lat');
  });

  it('refuses an empty name before any request', async () => {
    const user = userEvent.setup();
    renderApp(
      <EditDrawer
        target={{ mode: 'edit', kind: 'stations', id: 'CML', detail: station }}
        onClose={vi.fn()}
        onSaved={vi.fn()}
      />,
    );
    const name = await screen.findByRole('textbox', { name: 'Name (English)' });
    await user.clear(name);
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findAllByText('Required')).not.toHaveLength(0);
  });

  it('creates a place at the clicked point', async () => {
    const sent: Record<string, unknown>[] = [];
    server.use(
      http.post('*/api/v1/br/map/places/', async ({ request }) => {
        sent.push((await request.json()) as Record<string, unknown>);
        return HttpResponse.json({ kind: 'place', id: 'p1', name_en: 'Gate' });
      }),
    );
    const saved = vi.fn();
    const user = userEvent.setup();
    renderApp(
      <EditDrawer
        target={{ mode: 'create', lat: 23.46, lon: 91.18 }}
        onClose={vi.fn()}
        onSaved={saved}
      />,
    );
    expect(await screen.findByText('Position: 23.46000, 91.18000')).toBeInTheDocument();
    await user.type(screen.getByRole('textbox', { name: 'Name (Bangla)' }), 'গেট');
    await user.type(screen.getByRole('textbox', { name: 'Name (English)' }), 'Gate');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(saved).toHaveBeenCalledWith('places', 'p1'));
    expect(sent[0]).toMatchObject({
      name_en: 'Gate',
      lat: 23.46,
      lon: 91.18,
      kind: 'LEVEL_CROSSING',
    });
  });

  it('sends a clicked position with at most six decimals, which is all the server takes', async () => {
    const sent: Record<string, unknown>[] = [];
    server.use(
      http.post('*/api/v1/br/map/places/', async ({ request }) => {
        sent.push((await request.json()) as Record<string, unknown>);
        return HttpResponse.json({ kind: 'place', id: 'p1', name_en: 'Gate' });
      }),
    );
    const user = userEvent.setup();
    renderApp(
      <EditDrawer
        target={{ mode: 'create', lat: 23.641349999999996, lon: 90.40000000000002 }}
        onClose={vi.fn()}
        onSaved={vi.fn()}
      />,
    );
    await user.type(await screen.findByRole('textbox', { name: 'Name (Bangla)' }), 'গেট');
    await user.type(screen.getByRole('textbox', { name: 'Name (English)' }), 'Gate');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect([sent[0]!.lat, sent[0]!.lon]).toEqual([23.64135, 90.4]);
  });

  it('edits the km ranges of the line and shows the server refusal for an overlap', async () => {
    const sent: unknown[] = [];
    server.use(
      http.get('*/api/v1/br/map/lines/L01/', () =>
        HttpResponse.json({
          kind: 'line',
          id: 'l1',
          code: 'L01',
          gauge: 'BG',
          track: 'D',
          stores: [
            { key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' },
            { key: 'SSAE/WAY-LKM', name_bn: 'লাকসাম', name_en: 'Laksam' },
          ],
          jurisdiction: [{ km_from: 0, km_to: 20, office: 'SSAE/WAY-CML', auto: true }],
        }),
      ),
      http.patch('*/api/v1/br/map/segments/sg1/', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          {
            error: {
              code: 'validation_error',
              message: 'Two ranges overlap.',
              message_en: 'Two ranges overlap.',
              details: [{ field: 'ranges', code: 'overlap', message: 'Two ranges overlap.' }],
            },
          },
          { status: 400 },
        );
      }),
    );
    const saved = vi.fn();
    const user = userEvent.setup();
    renderApp(
      <EditDrawer
        target={{ mode: 'edit', kind: 'segments', id: 'sg1', detail: segment }}
        onClose={vi.fn()}
        onSaved={saved}
      />,
    );
    const section = await screen.findByRole('region', { name: 'Jurisdiction (by km)' });
    await waitFor(() => expect(within(section).getAllByRole('spinbutton')).toHaveLength(2));
    await user.click(within(section).getByRole('button', { name: 'Add range' }));
    const from = within(section).getAllByRole('spinbutton', { name: 'km from' })[1]!;
    await user.clear(from);
    await user.type(from, '10');
    await user.clear(screen.getByRole('textbox', { name: 'Traction' }));
    await user.type(screen.getByRole('textbox', { name: 'Traction' }), 'Electric');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByText('Two ranges overlap.')).toBeInTheDocument();
    expect(saved).not.toHaveBeenCalled();
    expect(sent).toEqual([
      {
        line: { traction: 'Electric' },
        ranges: [
          { km_from: 0, km_to: 20, office: 'SSAE/WAY-CML' },
          { km_from: 10, km_to: 0, office: 'SSAE/WAY-CML' },
        ],
      },
    ]);
  });
});
