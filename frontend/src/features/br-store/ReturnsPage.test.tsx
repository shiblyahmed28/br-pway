import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import ReturnsPage from './ReturnsPage';

const page = (results: unknown[], extra = {}) => ({
  count: results.length,
  next: null,
  previous: null,
  results,
  ...extra,
});

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('ReturnsPage', () => {
  it('reports damage from the Damage tab and sends the quantity and reason', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () =>
        HttpResponse.json([{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }]),
      ),
      http.get('*/api/v1/br/requisitions/', () =>
        HttpResponse.json(
          page([], { counts: { pending: 0, to_issue: 0, done: 0, closed: 0, draft: 0 } }),
        ),
      ),
      http.get('*/api/v1/br/damage/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/stock-in/items/', () =>
        HttpResponse.json([
          {
            id: 'i1',
            code: 'PW-1',
            name_bn: 'ফিস প্লেট',
            name_en: 'Fish plate',
            uom: 'NOS',
            ft_in: false,
          },
        ]),
      ),
      http.post('*/api/v1/br/damage/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json({ id: 'd1', stage: 'WAITING' }, { status: 201 });
      }),
    );
    renderApp(<ReturnsPage />);
    await user.click(await screen.findByRole('tab', { name: 'Damage' }));
    await user.click(await screen.findByRole('combobox', { name: 'Item' }));
    await user.click(
      await screen.findByText('PW-1 · Fish plate', { selector: '.ant-select-item-option-content' }),
    );
    await user.type(screen.getAllByLabelText('Quantity').at(-1) as HTMLElement, '5');
    await user.type(screen.getByLabelText('What damaged it'), 'broken');
    await user.click(screen.getByRole('button', { name: 'Report' }));
    await screen.findByText(/Reported/);
    expect(seen[0]).toMatchObject({
      office: 'SSAE/WAY-CML',
      item: 'i1',
      qty: '5',
      reason: 'broken',
    });
  });
});

describe('ReturnsPage other tabs', () => {
  const stores = () =>
    http.get('*/api/v1/br/direct-out/stores/', () =>
      HttpResponse.json([{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }]),
    );
  const items = () =>
    http.get('*/api/v1/br/stock-in/items/', () =>
      HttpResponse.json([
        {
          id: 'i1',
          code: 'PW-1',
          name_bn: 'ফিস প্লেট',
          name_en: 'Fish plate',
          uom: 'NOS',
          ft_in: false,
        },
      ]),
    );
  const requisitions = () =>
    http.get('*/api/v1/br/requisitions/', () =>
      HttpResponse.json(
        page([], { counts: { pending: 0, to_issue: 0, done: 0, closed: 0, draft: 0 } }),
      ),
    );

  it('moves stock between categories from the Category move tab', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    server.use(
      stores(),
      items(),
      requisitions(),
      http.get('*/api/v1/br/pool-moves/', () => HttpResponse.json(page([]))),
      http.post('*/api/v1/br/pool-moves/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json({ id: 'm1', stage: 'POSTED' }, { status: 201 });
      }),
    );
    renderApp(<ReturnsPage />);
    await user.click(await screen.findByRole('tab', { name: 'Category move' }));
    await user.click(await screen.findByRole('combobox', { name: 'Item' }));
    await user.click(
      await screen.findByText('PW-1 · Fish plate', { selector: '.ant-select-item-option-content' }),
    );
    await user.type(screen.getAllByLabelText('Quantity').at(-1) as HTMLElement, '7');
    await user.type(screen.getAllByLabelText('Reason').at(-1) as HTMLElement, 'moved');
    await user.click(screen.getByRole('button', { name: 'Move' }));
    await screen.findByText('Moved.');
    expect(seen[0]).toMatchObject({
      office: 'SSAE/WAY-CML',
      item: 'i1',
      qty: '7',
      reason: 'moved',
      from_pool: 'IMP',
      to_pool: 'SAR',
    });
  });

  it('says so when no issue waits for recovered material', async () => {
    const user = userEvent.setup();
    server.use(
      stores(),
      items(),
      requisitions(),
      http.get('*/api/v1/br/stock-in/lookup/', () =>
        HttpResponse.json({ issues: [], projects: [] }),
      ),
    );
    renderApp(<ReturnsPage />);
    await user.click(await screen.findByRole('tab', { name: 'Recovered' }));
    expect(await screen.findByText('Recovered material')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Receive' })).toBeDisabled();
  });

  it('returns unused material against a direct stock out challan', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () => HttpResponse.json([])),
      http.get('*/api/v1/br/requisitions/', () =>
        HttpResponse.json(
          page([], { counts: { pending: 0, to_issue: 0, done: 0, closed: 0, draft: 0 } }),
        ),
      ),
      http.get('*/api/v1/br/direct-out/', () =>
        HttpResponse.json(
          page([
            {
              id: 'd1',
              challan_no: 'CH/CML/1',
              receiver_name_bn: 'রহিম',
              receiver_name_en: 'Rahim',
            },
          ]),
        ),
      ),
      http.get('*/api/v1/br/direct-out/d1/', () =>
        HttpResponse.json({
          id: 'd1',
          lines: [
            { line_no: 1, item: 'i1', item_code: 'PW-1', qty: '100', pool: 'IMP', grade: 'NEW' },
          ],
        }),
      ),
      http.post('*/api/v1/br/direct-out/d1/return/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json({ id: 'r1' }, { status: 201 });
      }),
    );
    renderApp(<ReturnsPage />);
    await user.click(await screen.findByRole('tab', { name: 'Direct stock out' }));
    await user.click(await screen.findByRole('combobox', { name: 'Challan' }));
    await user.click(
      await screen.findByText('CH/CML/1 · Rahim', { selector: '.ant-select-item-option-content' }),
    );
    await user.click(await screen.findByRole('combobox', { name: 'Item' }));
    await user.click(
      await screen.findByText('PW-1', { selector: '.ant-select-item-option-content' }),
    );
    await user.type(screen.getAllByLabelText('Quantity').at(-1) as HTMLElement, '30');
    await user.click(screen.getAllByRole('button', { name: 'Return' }).at(-1) as HTMLElement);
    await vi.waitFor(() =>
      expect(seen).toEqual([{ item: 'i1', qty: '30', grade: 'NEW', reason: '' }]),
    );
  });
});
