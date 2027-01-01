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
      uom_bn: 'টি',
      pool: 'IMP',
      grade: 'NEW',
      qty_needed: 200,
      qty_ordered: 0,
    },
  ],
};
const line = (id: string, name: string, qty: number) => ({
  id,
  line_no: 1,
  item: id,
  item_code: `PW-${id}`,
  item_name_bn: name,
  item_name_en: name,
  uom: 'NOS',
  pool: 'IMP',
  grade: 'NEW',
  qty,
  accepted_qty: null as number | null,
  qty_received: null as number | null,
  qty_damaged: 0,
  qty_short: 0,
  qty_returned: 0,
  reason: '',
});
const order = {
  id: 'o1',
  stage: 'ORDERED',
  source: office('SSAE/WAY-LKM', 'Laksam'),
  destination: office('SSAE/WAY-CML', 'Cumilla'),
  resolver_office: office('SUBDIV-CML', 'Cumilla sub-division'),
  lines: [line('ol1', 'Fish plate', 200)],
  challan_no: '',
  gate_pass_no: '',
  inspection_required: false,
  carrier: null,
  ordered_by_role: 'AEN',
  created_at: '2026-12-22T00:00:00Z',
  dispatched_at: null,
  received_at: null,
  request: 'r1',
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
              may_order: true,
              orders: { name_bn: 'কুমিল্লা', name_en: 'Cumilla', posts: ['AEN', 'SAEN'] },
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
    expect(within(drawer).getByLabelText('Quantity of Fish plate')).toHaveValue('200');
    await user.click(within(drawer).getByRole('button', { name: 'Place order' }));
    await screen.findByText('Transfer ordered.');
    expect(seen[0]).toMatchObject({
      request: 'r1',
      source: 'SSAE/WAY-LKM',
      lines: [{ request_line: 'l1', qty: '200', pool: 'IMP' }],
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
              may_order: true,
              orders: { name_bn: 'কুমিল্লা', name_en: 'Cumilla', posts: ['AEN', 'SAEN'] },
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
    expect(sent[0]).toMatchObject({ order_text: '২০০ টি ফিস প্লেট: লাকসাম হতে Cumilla' });
  });

  it('asks for several items in one request and leaves out a row that was removed', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    serveMe(meFixture({ permissions: [perm('br.transfer.request')] }));
    server.use(
      http.get('*/api/v1/br/transfer-requests/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/transfer-orders/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/transfer-items/', () => HttpResponse.json({ results: [] })),
      http.post('*/api/v1/br/transfer-requests/', async ({ request: r }) => {
        seen.push(await r.json());
        return HttpResponse.json(request, { status: 201 });
      }),
    );
    renderApp(<TransferPage />, '/br/transfer?item=i1&qty=8&office=SSAE/WAY-CML&reason=repair');
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByRole('button', { name: 'Remove this item' })).toBeDisabled();
    await user.click(within(dialog).getByRole('button', { name: 'Add item' }));
    expect(within(dialog).getAllByLabelText('Quantity')).toHaveLength(2);
    await user.type(within(dialog).getAllByLabelText('Quantity')[1]!, '5');
    await user.click(within(dialog).getAllByRole('button', { name: 'Remove this item' })[1]!);
    await user.click(within(dialog).getByRole('button', { name: 'Send request' }));
    await screen.findByText('Request sent to the AEN/SAEN.');
    expect(seen[0]).toMatchObject({ lines: [{ item: 'i1', grade: 'NEW', qty: '8' }] });
  });

  it('lets an officer ask for a store that is not live, and shows no button without one', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    let stores = [{ ...office('SSAE/WAY-CHKRA', 'Chakaria'), live: false }];
    serveMe(meFixture({ permissions: [perm('br.transfer.order')] }));
    server.use(
      http.get('*/api/v1/br/transfer-stores/', () => HttpResponse.json(stores)),
      http.get('*/api/v1/br/transfer-requests/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/transfer-orders/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/transfer-items/', () =>
        HttpResponse.json({
          results: [
            { id: 'i1', code: 'PW-1', name_bn: 'ফিস প্লেট', name_en: 'Fish plate', uom: 'NOS' },
          ],
        }),
      ),
      http.post('*/api/v1/br/transfer-requests/', async ({ request: r }) => {
        seen.push(await r.json());
        return HttpResponse.json(request, { status: 201 });
      }),
    );
    const { unmount } = renderApp(<TransferPage />);
    await user.click(await screen.findByRole('button', { name: 'Request transfer' }));
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText('Chakaria')).toBeInTheDocument();
    expect(within(dialog).getByText(/not live yet, so you ask in its name/)).toBeInTheDocument();
    await user.type(within(dialog).getByLabelText('Why is it needed'), 'first items');
    await user.click(within(dialog).getByRole('combobox', { name: 'Item' }));
    await user.click(
      await screen.findByText('PW-1 · Fish plate', { selector: '.ant-select-item-option-content' }),
    );
    await user.type(within(dialog).getByLabelText('Quantity'), '20');
    await user.click(within(dialog).getByRole('button', { name: 'Send request' }));
    await screen.findByText(/Request written/);
    expect(seen[0]).toMatchObject({ office: 'SSAE/WAY-CHKRA', reason: 'first items' });
    unmount();
    stores = [];
    renderApp(<TransferPage />);
    await screen.findByText('No requests.');
    expect(screen.queryByRole('button', { name: 'Request transfer' })).not.toBeInTheDocument();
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

  it('sends the code to the SSAE and lets the items go only with it', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    let codes = 0;
    detail(['dispatch'], { ...order, carrier: { id: 'p1', name_bn: 'করিম', name_en: 'Karim' } }, [
      http.post('*/api/v1/br/transfer-orders/o1/otp/', async ({ request: r }) => {
        seen.push(await r.json());
        return HttpResponse.json({
          otp_required: true,
          challenges: { incharge: { challenge_id: 'c1', channel: 'EMAIL', masked_target: 's***' } },
        });
      }),
      http.post('*/api/v1/br/transfer-orders/o1/dispatch/', async ({ request: r }) => {
        seen.push(await r.json());
        codes += 1;
        return codes === 1
          ? HttpResponse.json(
              { error: { code: 'validation_error', message: 'Wrong code.', details: [] } },
              { status: 400 },
            )
          : HttpResponse.json({ ...order, stage: 'IN_TRANSIT' });
      }),
    ]);
    expect(await screen.findByLabelText('Timeline')).toBeInTheDocument();
    expect(screen.getByText(/Laksam → Cumilla/)).toBeInTheDocument();
    await user.click(
      screen.getByRole('button', { name: 'Items ready, send the code to the SSAE' }),
    );
    const box = await screen.findByRole('dialog');
    await user.type(within(box).getByRole('textbox'), '111111');
    await user.click(within(box).getByRole('button', { name: /Confirm/ }));
    expect(await within(box).findByRole('alert')).toBeInTheDocument();
    await user.clear(within(box).getByRole('textbox'));
    await user.type(within(box).getByRole('textbox'), '222222');
    await user.click(within(box).getByRole('button', { name: /Confirm/ }));
    await screen.findByText('Sent.');
    expect(seen).toEqual([
      { carrier: 'p1' },
      { codes: { incharge: { challenge_id: 'c1', code: '111111' } } },
      { codes: { incharge: { challenge_id: 'c1', code: '222222' } } },
    ]);
    expect(screen.queryByRole('button', { name: 'Cancel order' })).not.toBeInTheDocument(); // no order right
  });

  it('lets the SSAE say "not my instruction"', async () => {
    const user = userEvent.setup();
    const seen: string[] = [];
    detail(['deny'], { ...order, stage: 'READY' }, [
      http.post('*/api/v1/br/transfer-orders/o1/deny/', () => {
        seen.push('deny');
        return HttpResponse.json(order);
      }),
    ]);
    await user.click(await screen.findByRole('button', { name: 'Not my instruction' }));
    await user.click(await screen.findByRole('button', { name: 'OK' }));
    await screen.findByText(/The items stay in the store/);
    expect(seen).toEqual(['deny']);
  });

  it('counts each item: a correct one needs no typing, a short or damaged one asks why', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    const lines = [line('a', 'Fish plate', 200), line('b', 'Bolt', 50)];
    detail(['receive'], { ...order, stage: 'IN_TRANSIT', lines, challan_no: 'CH-1' }, [
      http.post('*/api/v1/br/transfer-orders/o1/receive/', async ({ request: r }) => {
        seen.push(await r.json());
        return HttpResponse.json({ ...order, stage: 'SHORTAGE' });
      }),
    ]);
    const good = await screen.findByLabelText('Bolt: received good');
    expect(good).toHaveValue('50');
    expect(screen.getByLabelText('Bolt: reason')).toBeDisabled();
    await user.clear(good);
    await user.type(good, '40');
    await user.clear(screen.getByLabelText('Bolt: damaged'));
    await user.type(screen.getByLabelText('Bolt: damaged'), '3');
    expect(within(good.closest('tr')!).getByText('7')).toBeInTheDocument(); // short, worked out
    await user.type(screen.getByLabelText('Bolt: reason'), 'lost');
    await user.click(screen.getByRole('button', { name: 'Received' }));
    await screen.findByText('Received.');
    expect(seen[0]).toEqual({
      lines: [
        { line: 'a', qty_good: '200', qty_damaged: '0', reason: '' },
        { line: 'b', qty_good: '40', qty_damaged: '3', reason: 'lost' },
      ],
    });
  });

  it('fills the count in with Bangla digits on the Bangla page and sends Latin ones (BUG-220)', async () => {
    await act(() => i18n.changeLanguage('bn'));
    const user = userEvent.setup();
    const seen: unknown[] = [];
    const lines = [line('b', 'Bolt', 50)];
    detail(['receive'], { ...order, stage: 'IN_TRANSIT', lines, challan_no: 'CH-1' }, [
      http.post('*/api/v1/br/transfer-orders/o1/receive/', async ({ request: r }) => {
        seen.push(await r.json());
        return HttpResponse.json({ ...order, stage: 'RECEIVED' });
      }),
    ]);
    expect(await screen.findByDisplayValue('৫০')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'বুঝে পেয়েছি' }));
    await vi.waitFor(() => expect(seen).toHaveLength(1));
    expect(seen[0]).toEqual({
      lines: [{ line: 'b', qty_good: '50', qty_damaged: '0', reason: '' }],
    });
  });

  it('asks why for a short item when the quantity is typed in Bangla digits (BUG-221)', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    const lines = [line('b', 'Bolt', 50)];
    detail(['receive'], { ...order, stage: 'IN_TRANSIT', lines, challan_no: 'CH-1' }, [
      http.post('*/api/v1/br/transfer-orders/o1/receive/', async ({ request: r }) => {
        seen.push(await r.json());
        return HttpResponse.json({ ...order, stage: 'SHORTAGE' });
      }),
    ]);
    const good = await screen.findByLabelText('Bolt: received good');
    await user.clear(good);
    await user.type(good, '৪৫');
    expect(within(good.closest('tr')!).getByText('5')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Bolt: reason'), 'lost');
    await user.click(screen.getByRole('button', { name: 'Received' }));
    await screen.findByText('Received.');
    expect(seen[0]).toEqual({
      lines: [{ line: 'b', qty_good: '45', qty_damaged: '0', reason: 'lost' }],
    });
  });

  it('receives what was found after the officer sent the difference back', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    const lines = [{ ...line('a', 'Fish plate', 200), qty_received: 170, qty_short: 30 }];
    detail(['receive', 'recount'], { ...order, stage: 'SHORTAGE', lines }, [
      http.post('*/api/v1/br/transfer-orders/o1/recount/', async ({ request: r }) => {
        seen.push(await r.json());
        return HttpResponse.json({ ...order, stage: 'RECEIVED' });
      }),
    ]);
    await user.type(await screen.findByLabelText('Fish plate: found now'), '30');
    expect(screen.getByRole('button', { name: 'Send again' })).toBeDisabled();
    await user.type(screen.getByLabelText('What happened'), 'found in the wagon');
    await user.click(screen.getByRole('button', { name: 'Send again' }));
    await screen.findByText('Done.');
    expect(seen[0]).toEqual({
      reason: 'found in the wagon',
      lines: [{ line: 'a', qty_found: '30' }],
    });
  });

  it('closes a transfer to a store that is not live with the signed challan', async () => {
    const user = userEvent.setup();
    const sent = { ...order, stage: 'IN_TRANSIT', challan_no: 'CH-1', closes_by_paper: true };
    const seen: string[] = [];
    detail(['dispatch', 'receive'], { ...sent, papers: [{ id: 'f1', name: 'signed.pdf' }] }, [
      http.post('*/api/v1/br/transfer-orders/o1/close-paper/', () => {
        seen.push('close');
        return HttpResponse.json({ ...sent, stage: 'CLOSED' });
      }),
    ]);
    expect(await screen.findByLabelText('Photo or PDF of the signed challan')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'signed.pdf' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Received' })).not.toBeInTheDocument(); // it does not count here
    await user.click(screen.getByRole('button', { name: 'Close the transfer' }));
    await screen.findByText('Done.');
    expect(seen).toEqual(['close']);
  });

  it('shows who a request waits for and sends it on', async () => {
    const user = userEvent.setup();
    const seen: string[] = [];
    serveMe(meFixture({ permissions: [perm('br.transfer.order')] }));
    const asked = { ...office('DEN1-CTG', 'DEN/1'), posts: ['DEN'] };
    server.use(
      http.get('*/api/v1/br/transfer-requests/', () =>
        HttpResponse.json(page([{ ...request, asked, next: office('CE-E', 'CE East') }])),
      ),
      http.get('*/api/v1/br/transfer-orders/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/transfer-items/', () => HttpResponse.json({ results: [] })),
      http.post('*/api/v1/br/transfer-requests/r1/pass-on/', () => {
        seen.push('on');
        return HttpResponse.json(request);
      }),
    );
    renderApp(<TransferPage />);
    expect(await screen.findByText('Waiting for: DEN, DEN/1')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Send on to CE East' }));
    await screen.findByText('Request sent on.');
    expect(seen).toEqual(['on']);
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
        reported_by: by,
        team: [],
      },
    });
    detail(['receive', 'inspect_approve'], withReport('someone-else'));
    expect(await screen.findByRole('button', { name: 'Approve report' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Received' })).toBeDisabled(); // not approved yet
  });

  it('shows the sending store no receive form', async () => {
    detail(['dispatch'], { ...order, stage: 'IN_TRANSIT', challan_no: 'CH-1' });
    await screen.findByRole('button', { name: 'Print challan' });
    expect(screen.queryByRole('button', { name: 'Received' })).not.toBeInTheDocument();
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
