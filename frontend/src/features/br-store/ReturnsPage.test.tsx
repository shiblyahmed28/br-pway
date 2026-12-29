import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import * as client from '@/api/client';
import i18n from '@/i18n';
import { meFixture, perm, serveMe } from '@/test/fixtures';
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
  server.use(http.get('*/api/v1/br/returns/', () => HttpResponse.json(page([]))));
});

describe('ReturnsPage', () => {
  it('opens the move tab filled in from a row of current stock', async () => {
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () =>
        HttpResponse.json([
          { key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' },
          { key: 'SSAE/WAY-LKM', name_bn: 'লাকসাম', name_en: 'Laksam' },
        ]),
      ),
      http.get('*/api/v1/br/requisitions/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/pool-moves/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/stock-in/items/', ({ request }) => {
        const url = new URL(request.url);
        expect(url.searchParams.get('office')).toBe('SSAE/WAY-LKM');
        return HttpResponse.json([
          {
            id: 'i1',
            code: 'PW-1',
            name_bn: 'ফিস প্লেট',
            name_en: 'Fish plate',
            uom: 'NOS',
            ft_in: false,
          },
        ]);
      }),
    );
    renderApp(
      <ReturnsPage />,
      '/?tab=move&office=SSAE%2FWAY-LKM&item=i1&code=PW-1&pool=SAR&grade=SH',
    );
    expect(await screen.findByText('PW-1 · Fish plate')).toBeInTheDocument();
    expect(screen.getByText('S/H')).toBeInTheDocument();
  });

  it('lets the In-Charge stop waiting for recovered material, with a reason', async () => {
    const user = userEvent.setup();
    let body: unknown;
    serveMe(meFixture({ permissions: [perm('br.store.approve')] }));
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () =>
        HttpResponse.json([{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }]),
      ),
      http.get('*/api/v1/br/requisitions/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/stock-in/items/', () => HttpResponse.json([])),
      http.get('*/api/v1/br/stock-in/lookup/', () =>
        HttpResponse.json({
          batches: [],
          issues: [
            {
              id: 'd1',
              challan_no: 'CH-1',
              receiver_name_bn: 'করিম',
              receiver_name_en: 'Karim',
              gang: '12',
              lines: [
                {
                  item_code: 'PW-1',
                  item_name_bn: 'ফিস প্লেট',
                  item_name_en: 'Fish plate',
                  qty: '30.000',
                  uom: 'NOS',
                },
              ],
              issued: '30.000',
              expected: null,
              unused: '2.000',
              sh: '6.000',
              us: '20.000',
              received: '26.000',
              open: '2.000',
            },
          ],
          rate_kinds: [],
          paper_kinds: ['AGAINST_PR', 'PROJECT', 'CONTRACT', 'SECTION_REHAB', 'DIRECT'],
          approvers: {
            AGAINST_PR: ['incharge', 'subdiv'],
            PROJECT: ['incharge', 'subdiv'],
            CONTRACT: ['incharge', 'subdiv'],
            SECTION_REHAB: ['incharge', 'subdiv'],
            RECOVERED: ['incharge', 'subdiv'],
            DIRECT: ['subdiv'],
          },
          late_reason_days: 3,
        }),
      ),
      http.post('*/api/v1/br/direct-out/d1/close-recovery/', async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ id: 'd1' });
      }),
    );
    renderApp(<ReturnsPage />, '/?tab=recovered');
    // given, expected, unused, S/H, U/S, still open (docs/mockup/theme.html, ফেরত ও উদ্ধার)
    const row = await screen.findByRole('row', { name: /CH-1/ });
    expect(row).toHaveTextContent('CH-1KarimGang 12Fish plate303026202');
    await user.click(await screen.findByRole('button', { name: 'Stop waiting' }));
    await user.type(within(await screen.findByRole('dialog')).getByLabelText('Reason'), 'lost');
    await user.click(screen.getAllByRole('button', { name: 'Stop waiting' }).at(-1) as HTMLElement);
    await waitFor(() => expect(body).toEqual({ reason: 'lost' }));
  });

  it('reports damage with a photo from the Damage tab', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    const photos: unknown[] = [];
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
    const upload = vi.spyOn(client, 'apiUpload').mockImplementation((path, form) => {
      photos.push([path, form.get('owner_type'), form.get('owner_id')]);
      return Promise.resolve(undefined as never);
    });
    renderApp(<ReturnsPage />);
    await user.click(await screen.findByRole('tab', { name: 'Damage' }));
    await user.click(await screen.findByRole('combobox', { name: 'Item' }));
    await user.click(
      await screen.findByText('PW-1 · Fish plate', { selector: '.ant-select-item-option-content' }),
    );
    await user.type(screen.getAllByLabelText('Quantity').at(-1) as HTMLElement, '5');
    await user.type(screen.getByLabelText('What happened'), 'broken');
    await user.click(screen.getByRole('button', { name: 'Add an item' }));
    expect(screen.getByRole('button', { name: 'Report' })).toBeDisabled(); // the second item is empty
    await user.click(screen.getAllByRole('button', { name: 'Remove this item' })[1] as HTMLElement);
    const photo = new File(['x'], 'broken.png', { type: 'image/png' });
    await user.upload(screen.getByLabelText('Photos or papers'), photo);
    await user.click(screen.getByRole('button', { name: 'Report' }));
    await screen.findByText(/Reported/);
    expect(seen[0]).toMatchObject({
      office: 'SSAE/WAY-CML',
      lines: [{ item: 'i1', pool: 'IMP', grade: 'NEW', qty: '5' }],
      reason: 'broken',
    });
    expect(photos).toEqual([['/api/v1/attachments/', 'br_store.damage', 'd1']]);
    upload.mockRestore();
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
        return HttpResponse.json({ id: 'm1', stage: 'WAITING_INCHARGE' }, { status: 201 });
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
    await screen.findByText(/^Sent for approval/);
    expect(seen[0]).toMatchObject({
      office: 'SSAE/WAY-CML',
      lines: [{ item: 'i1', qty: '7', grade: 'NEW', from_pool: 'IMP', to_pool: 'SAR' }],
      reason: 'moved',
    });
  });

  it('lists the returns with their answer and lets the writer correct one', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    const paper = {
      id: 'b1',
      stage: 'SENT_BACK',
      note: 'only 3 came',
      office: 'SSAE/WAY-CML',
      number: 'REQ-1',
      line_no: 1,
      item_code: 'PW-1',
      item_name_bn: 'ফিস প্লেট',
      item_name_en: 'Fish plate',
      uom: 'NOS',
      qty: '5.000',
      pool: 'IMP',
      grade: 'NEW',
      reason: 'left over',
      at: '2026-12-29T00:00:00Z',
      mine: true,
      reversal: null,
    };
    server.use(
      stores(),
      requisitions(),
      http.get('*/api/v1/br/returns/', () =>
        HttpResponse.json(
          page([paper, { ...paper, id: 'b2', number: 'REQ-2', stage: 'WAITING', mine: false }]),
        ),
      ),
      http.post('*/api/v1/br/returns/b1/submit/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json({ ...paper, stage: 'WAITING' });
      }),
    );
    renderApp(<ReturnsPage />);
    expect(await screen.findByText('Sent back for correction')).toBeInTheDocument();
    const other = screen.getByRole('row', { name: /REQ-2/ });
    expect(within(other).queryByRole('button')).toBeNull(); // somebody else wrote it
    const qty = screen.getByLabelText('Quantity REQ-1');
    await user.clear(qty);
    await user.type(qty, '3');
    await user.click(screen.getByRole('button', { name: 'Send again' }));
    await waitFor(() => expect(seen).toEqual([{ qty: '3' }]));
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
    await user.click(
      screen.getAllByRole('button', { name: 'Send to the In-Charge' }).at(-1) as HTMLElement,
    );
    await vi.waitFor(() => expect(seen).toEqual([{ item: 'i1', qty: '30', reason: '' }]));
  });
});
