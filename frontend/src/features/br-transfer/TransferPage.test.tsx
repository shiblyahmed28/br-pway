import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { Route, Routes } from 'react-router';
import i18n from '@/i18n';
import { meFixture, page, perm, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import TransferDetailPage from './TransferDetailPage';
import TransferPage from './TransferPage';

const office = (key: string, en: string) => ({ key, name_bn: en, name_en: en });
const request = {
  id: 'r1',
  no: 'TRQ-1',
  office: office('SSAE/WAY-CML', 'Cumilla'),
  status: 'OPEN',
  reason: 'repair',
  needed_by: null,
  requisition_ref: '',
  note: '',
  created_at: '2026-12-22T00:00:00Z',
  lines: [
    {
      id: 'l1',
      item: 'i1',
      item_code: 'PW-1',
      item_name_bn: 'ফিস প্লেট',
      item_name_en: 'Fish plate',
      uom: 'NOS',
      pool: 'IMP',
      grade: 'NEW',
      qty_needed: 200,
      qty_ordered: 0,
    },
  ],
};
const order = {
  id: 'o1',
  stage: 'ORDERED',
  source: office('SSAE/WAY-LKM', 'Laksam'),
  destination: office('SSAE/WAY-CML', 'Cumilla'),
  resolver_office: office('SUBDIV-CML', 'Cumilla sub-division'),
  item: 'i1',
  item_code: 'PW-1',
  item_name_bn: 'ফিস প্লেট',
  item_name_en: 'Fish plate',
  uom: 'NOS',
  pool: 'IMP',
  grade: 'NEW',
  qty: 200,
  qty_received: null,
  shortage_qty: 0,
  qty_returned: 0,
  challan_no: '',
  gate_pass_no: '',
  inspection_required: false,
  carrier: null,
  ordered_by_role: 'AEN',
  created_at: '2026-12-22T00:00:00Z',
  dispatched_at: null,
  received_at: null,
  request_line: 'l1',
  order_text_bn: 'আদেশ',
  number: 'TRF-1',
  inspection: null,
};

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('Transfer pages', () => {
  it('finds spare stock and opens the order drawer with the wording prefilled', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    serveMe(meFixture({ permissions: [perm('br.transfer.order')] }));
    server.use(
      http.get('*/api/v1/br/transfer-requests/', () => HttpResponse.json(page([request]))),
      http.get('*/api/v1/br/transfer-orders/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/transfer-items/', () =>
        HttpResponse.json({
          results: [
            { id: 'i1', code: 'PW-1', name_bn: 'ফিস প্লেট', name_en: 'Fish plate', uom: 'NOS' },
          ],
        }),
      ),
      http.get('*/api/v1/br/transfer-people/', () =>
        HttpResponse.json({ results: [{ id: 'p1', name_bn: 'করিম', name_en: 'Karim' }] }),
      ),
      http.get('*/api/v1/br/availability/', () =>
        HttpResponse.json({
          results: [
            {
              office: 'SSAE/WAY-LKM',
              office_name_bn: 'লাকসাম',
              office_name_en: 'Laksam',
              pool: 'IMP',
              free: 500,
              reorder: 100,
              spare: 400,
              covers: true,
              distance_km: 22,
            },
          ],
        }),
      ),
      http.post('*/api/v1/br/transfer-orders/', async ({ request: r }) => {
        seen.push(await r.json());
        return HttpResponse.json(order, { status: 201 });
      }),
    );
    renderApp(<TransferPage />);
    await user.click(await screen.findByRole('combobox', { name: 'Item' }));
    await user.click(
      await screen.findByText('PW-1 · Fish plate', { selector: '.ant-select-item-option-content' }),
    );
    await user.click(screen.getByRole('button', { name: 'Search' }));
    expect(await screen.findByText('22 km')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Order' }));
    const drawer = await screen.findByRole('dialog');
    const text = within(drawer).getByLabelText('Order wording') as HTMLTextAreaElement;
    expect(text.value).toContain('লাকসাম'); // the printed wording is always Bangla
    expect(within(drawer).getByLabelText('Quantity')).toHaveValue('200');
    await user.click(within(drawer).getByRole('button', { name: 'Place order' }));
    await screen.findByText('Transfer ordered.');
    expect(seen[0]).toMatchObject({
      request_line: 'l1',
      source: 'SSAE/WAY-LKM',
      qty: '200',
      inspection: false,
    });
  });

  it('finds stock from a request in one click and uses the wording of master settings', async () => {
    const user = userEvent.setup();
    const asked: string[] = [];
    const sent: unknown[] = [];
    serveMe(meFixture({ permissions: [perm('br.transfer.order')] }));
    server.use(
      http.get('*/api/v1/br/transfer-requests/', () => HttpResponse.json(page([request]))),
      http.get('*/api/v1/br/transfer-orders/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/transfer-items/', () => HttpResponse.json({ results: [] })),
      http.get('*/api/v1/br/transfer-people/', () => HttpResponse.json({ results: [] })),
      http.get('*/api/v1/br/availability/', ({ request: r }) => {
        asked.push(new URL(r.url).search);
        return HttpResponse.json({
          order_text_template: '{qty} {uom} {item}: {source} হতে {destination}',
          results: [
            {
              office: 'SSAE/WAY-LKM',
              office_name_bn: 'লাকসাম',
              office_name_en: 'Laksam',
              pool: 'IMP',
              free: 500,
              reorder: 100,
              spare: 400,
              covers: true,
              distance_km: 22,
            },
          ],
        });
      }),
      http.post('*/api/v1/br/transfer-orders/', async ({ request: r }) => {
        sent.push(await r.json());
        return HttpResponse.json(order, { status: 201 });
      }),
    );
    renderApp(<TransferPage />);
    await user.click(await screen.findByRole('button', { name: 'Find stock' }));
    expect(await screen.findByText('22 km')).toBeInTheDocument();
    expect(asked[0]).toContain('for_office=SSAE%2FWAY-CML');
    await user.click(screen.getByRole('button', { name: 'Order' }));
    const drawer = await screen.findByRole('dialog');
    await user.click(within(drawer).getByRole('button', { name: 'Place order' }));
    await screen.findByText('Transfer ordered.');
    expect(sent[0]).toMatchObject({ order_text: '২০০ NOS ফিস প্লেট: লাকসাম হতে Cumilla' });
  });

  it('opens the request form filled in from a short requisition line', async () => {
    serveMe(meFixture({ permissions: [perm('br.transfer.request')] }));
    server.use(
      http.get('*/api/v1/br/transfer-requests/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/transfer-orders/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/transfer-items/', () =>
        HttpResponse.json({
          results: [
            { id: 'i1', code: 'PW-1', name_bn: 'ফিস প্লেট', name_en: 'Fish plate', uom: 'NOS' },
          ],
        }),
      ),
    );
    renderApp(
      <TransferPage />,
      '/br/transfer?item=i1&qty=8&office=SSAE/WAY-CML&requisition=REQ/0001&reason=REQ/0001',
    );
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getAllByDisplayValue('REQ/0001').length).toBeGreaterThan(0);
    expect(within(dialog).getByDisplayValue('8')).toBeInTheDocument();
    expect(await within(dialog).findByText(/PW-1 · Fish plate/)).toBeInTheDocument();
  });

  it('shows the timeline and lets the source dispatch with a carrier', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    serveMe(meFixture({ permissions: [perm('br.transfer.dispatch')] }));
    server.use(
      http.get('*/api/v1/br/transfer-orders/o1/', () =>
        HttpResponse.json({ ...order, actions: ['dispatch'] }),
      ),
      http.get('*/api/v1/br/transfer-people/', () =>
        HttpResponse.json({ results: [{ id: 'p1', name_bn: 'করিম', name_en: 'Karim' }] }),
      ),
      http.post('*/api/v1/br/transfer-orders/o1/dispatch/', async ({ request: r }) => {
        seen.push(await r.json());
        return HttpResponse.json({ ...order, stage: 'IN_TRANSIT' });
      }),
    );
    renderApp(
      <Routes>
        <Route path="/br/transfer/:id" element={<TransferDetailPage />} />
      </Routes>,
      '/br/transfer/o1',
    );
    expect(await screen.findByLabelText('Timeline')).toBeInTheDocument();
    expect(screen.getByText(/Laksam → Cumilla/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Dispatch' })).toBeDisabled();
    await user.click(screen.getByRole('combobox', { name: 'Carrier' }));
    await user.click(
      await screen.findByText('Karim', { selector: '.ant-select-item-option-content' }),
    );
    await user.click(screen.getByRole('button', { name: 'Dispatch' }));
    await screen.findByText('Sent.');
    expect(seen[0]).toEqual({ carrier: 'p1' });
    expect(screen.queryByRole('button', { name: 'Cancel order' })).not.toBeInTheDocument(); // no order right
  });

  /** `actions`: what the server says this person may do, at the store that does the step. */
  const detail = (actions: string[], doc: object, extra: Parameters<typeof server.use> = []) => {
    serveMe(meFixture({ permissions: [perm('br.transfer.receive')] }));
    server.use(
      http.get('*/api/v1/br/transfer-orders/o1/', () => HttpResponse.json({ ...doc, actions })),
      http.get('*/api/v1/br/transfer-people/', () => HttpResponse.json({ results: [] })),
      ...extra,
    );
    renderApp(
      <Routes>
        <Route path="/br/transfer/:id" element={<TransferDetailPage />} />
      </Routes>,
      '/br/transfer/o1',
    );
  };

  it('lets the destination receive what arrived and name the reason for a shortage', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    detail(
      ['receive'],
      { ...order, stage: 'IN_TRANSIT', challan_no: 'CH-1', gate_pass_no: 'GP-1' },
      [
        http.post('*/api/v1/br/transfer-orders/o1/receive/', async ({ request: r }) => {
          seen.push(await r.json());
          return HttpResponse.json({ ...order, stage: 'SHORTAGE' });
        }),
      ],
    );
    await user.type(await screen.findByPlaceholderText('200'), '150');
    await user.type(screen.getByPlaceholderText('Why some did not arrive'), 'lost');
    await user.click(screen.getByRole('button', { name: 'Receive' }));
    await screen.findByText('Received.');
    expect(seen[0]).toEqual({ qty_received: '150', shortage_reason: 'lost' });
  });

  it('holds the receipt until the report is approved and shows the approve button only to another officer', async () => {
    const withReport = (by: string) => ({
      ...order,
      stage: 'INSPECTION',
      inspection_required: true,
      inspection: {
        status: 'SUBMITTED',
        result: 'OK',
        report: 'fine',
        accepted_qty: null,
        reported_by: by,
        team: [],
      },
    });
    detail(['receive', 'inspect_approve'], withReport('someone-else'));
    expect(await screen.findByRole('button', { name: 'Approve report' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Receive' })).toBeDisabled(); // not approved yet
  });

  it('shows the sending store no receive form', async () => {
    detail(['dispatch'], { ...order, stage: 'IN_TRANSIT', challan_no: 'CH-1' });
    await screen.findByRole('button', { name: 'Print challan' });
    expect(screen.queryByRole('button', { name: 'Receive' })).not.toBeInTheDocument();
  });

  it('lets the orderer cancel an order that has not left', async () => {
    const user = userEvent.setup();
    const seen: string[] = [];
    detail(['cancel'], order, [
      http.post('*/api/v1/br/transfer-orders/o1/cancel/', () => {
        seen.push('cancel');
        return HttpResponse.json({ ...order, stage: 'CANCELLED' });
      }),
    ]);
    await user.click(await screen.findByRole('button', { name: 'Cancel order' }));
    await screen.findByText('Order cancelled.');
    expect(seen).toEqual(['cancel']);
  });
});
