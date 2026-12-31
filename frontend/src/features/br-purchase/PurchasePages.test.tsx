import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { Route, Routes } from 'react-router';
import i18n from '@/i18n';
import { meFixture, page, perm, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import PrDetailPage from './PrDetailPage';
import PurchaseRequisitionPage from './PurchaseRequisitionPage';

const head = {
  id: 'p1',
  no: 'PR-1',
  office: { key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' },
  status: 'PARTLY_RECEIVED',
  justification: 'clips',
  est_total: 5000,
  note: '',
  closed_reason: '',
  created_at: '2026-12-22T00:00:00Z',
  lines_count: 1,
  approved_total: 80,
  received_total: 40,
  percent: 50,
  missing_rates: 0,
  waiting: { step: 'supply', since: '2026-12-01T00:00:00Z', days: 21 },
};
const doc = {
  ...head,
  status: 'IN_APPROVAL',
  can_approve: true,
  waiting_on: [],
  steps: [
    {
      key: 'sent',
      state: 'done',
      since: null,
      at: '2026-12-22T00:00:00Z',
      days: 0,
      reason: '',
      by_bn: 'ইনচার্জ',
      by_en: 'In-Charge',
    },
    {
      key: 'sub_division',
      state: 'now',
      since: '2026-12-22T00:00:00Z',
      at: null,
      days: 7,
      reason: '',
      by_bn: '',
      by_en: '',
    },
    {
      key: 'division',
      state: 'next',
      since: null,
      at: null,
      days: null,
      reason: '',
      by_bn: '',
      by_en: '',
    },
  ],
  timeline: [{ at: '2026-12-22T00:00:00Z', action: 'submitted', actor: null }],
  lines: [
    {
      line_no: 1,
      item: 'i1',
      item_code: 'PW-1',
      item_name_bn: 'ক্লিপ',
      item_name_en: 'Clip',
      uom: 'NOS',
      pool: 'IMP',
      qty: 100,
      approved_qty: null,
      est_rate: 50,
      qty_received: 0,
      done: false,
    },
  ],
};

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('Purchase requisition pages', () => {
  it('lists requisitions with a status chip and the received progress', async () => {
    serveMe(meFixture({ permissions: [perm('br.pr.view')] }));
    server.use(
      http.get('*/api/v1/br/purchase-requisitions/', () => HttpResponse.json(page([head]))),
    );
    renderApp(<PurchaseRequisitionPage />);
    expect(await screen.findByText('PR-1')).toBeInTheDocument();
    expect(screen.getByText('Partly received')).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Received' })).toHaveAttribute(
      'aria-valuenow',
      '50',
    );
    expect(screen.getByText('Waits for supply · 21 day(s)')).toBeInTheDocument();
    // only who may start one is shown what to buy
    expect(screen.queryByText('Items to buy')).not.toBeInTheDocument();
  });

  const LOW = {
    item: 'i1',
    item_code: 'PW-1',
    item_name_bn: 'ক্লিপ',
    item_name_en: 'Clip',
    uom: 'NOS',
    ft_in: false,
    pool: 'IMP',
    stock: 100,
    reorder_level: 400,
    monthly_use: 300,
    asked: 0,
    suggested: 1200,
    last_rate: 50,
  };
  const inCharge = (rows: object[]) => {
    const seen: unknown[] = [];
    serveMe(meFixture({ permissions: [perm('br.pr.view'), perm('br.pr.create')] }));
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () => HttpResponse.json([head.office])),
      http.get('*/api/v1/br/purchase-requisitions/', () => HttpResponse.json(page([]))),
      http.get('*/api/v1/br/purchase-requisitions/low-items/', () =>
        HttpResponse.json({ results: rows }),
      ),
      http.post('*/api/v1/br/purchase-requisitions/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json({ ...doc, status: 'DRAFT' }, { status: 201 });
      }),
      http.post('*/api/v1/br/purchase-requisitions/p1/submit/', () => {
        seen.push('submit');
        return HttpResponse.json(doc);
      }),
    );
    return seen;
  };

  it('offers what runs short and sends it with the changed quantity', async () => {
    const user = userEvent.setup();
    const second = { ...LOW, item: 'i2', item_code: 'PW-2', suggested: 5, last_rate: null };
    const third = { ...LOW, item: 'i3', item_code: 'PW-3' };
    const seen = inCharge([LOW, second, third]);
    renderApp(<PurchaseRequisitionPage />);
    const ask = await screen.findByLabelText('Ask for PW-1');
    expect(ask).toHaveValue('1200');
    expect(screen.getByLabelText('Rate PW-1')).toHaveValue('50');
    expect(screen.getByText(/1 item\(s\) have no rate/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Send to AEN/SAEN' }));
    await screen.findByText('Fill the reason and at least one item.');
    await user.clear(ask);
    await user.type(ask, '700');
    await user.clear(screen.getByLabelText('Ask for PW-3')); // left out
    await user.type(screen.getByLabelText('Why buy these'), 'Km 12 to 14');
    await user.click(screen.getByRole('button', { name: 'Send to AEN/SAEN' }));
    await screen.findByText('The purchase requisition went to the AEN/SAEN.');
    expect(seen).toEqual([
      {
        office: 'SSAE/WAY-CML',
        justification: 'Km 12 to 14',
        lines: [
          { item: 'i1', pool: 'IMP', qty: '700', est_rate: '50' },
          { item: 'i2', pool: 'IMP', qty: '5' },
        ],
      },
      'submit',
    ]);
  });

  it('says that nothing runs short', async () => {
    inCharge([]);
    renderApp(<PurchaseRequisitionPage />);
    expect(await screen.findByText('No item is below its reorder level.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Ask for other items' })).toBeInTheDocument();
  });

  it('shows the steps with their age, and a missing rate as missing', async () => {
    serveMe(meFixture({ permissions: [perm('br.pr.view')] }));
    const line = { ...doc.lines[0], est_rate: null };
    server.use(
      http.get('*/api/v1/br/purchase-requisitions/p1/', () =>
        HttpResponse.json({ ...doc, can_approve: false, missing_rates: 1, lines: [line] }),
      ),
    );
    renderApp(
      <Routes>
        <Route path="/br/pr/:id" element={<PrDetailPage />} />
      </Routes>,
      '/br/pr/p1',
    );
    expect(await screen.findByText('Waits for the AEN/SAEN')).toBeInTheDocument();
    expect(screen.getByText('7 day(s)')).toBeInTheDocument();
    expect(screen.getByText('Next: DEN')).toBeInTheDocument();
    expect(screen.getByText('No rate')).toBeInTheDocument();
    expect(screen.getByText(/the CE decides too/)).toBeInTheDocument();
  });

  it('lets an approver cut a quantity and approve', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    serveMe(meFixture({ permissions: [perm('br.pr.view'), perm('br.pr.approve')] }));
    server.use(
      http.get('*/api/v1/br/purchase-requisitions/p1/', () => HttpResponse.json(doc)),
      http.post('*/api/v1/br/purchase-requisitions/p1/approve/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json({ ...doc, status: 'APPROVED_AWAITING_SUPPLY' });
      }),
    );
    renderApp(
      <Routes>
        <Route path="/br/pr/:id" element={<PrDetailPage />} />
      </Routes>,
      '/br/pr/p1',
    );
    await user.type(await screen.findByLabelText('Approved quantity PW-1'), '80');
    await user.click(screen.getByRole('button', { name: 'Approve' }));
    await screen.findByText('Done.');
    expect(seen[0]).toEqual({ quantities: { '1': '80' }, comment: '' });
  });

  it('lets the writer change a draft and saves it with a patch', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    serveMe(meFixture({ permissions: [perm('br.pr.view'), perm('br.pr.create')] }));
    const draft = { ...doc, status: 'DRAFT', can_approve: false };
    server.use(
      http.get('*/api/v1/br/purchase-requisitions/p1/', () => HttpResponse.json(draft)),
      http.patch('*/api/v1/br/purchase-requisitions/p1/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json(draft);
      }),
    );
    renderApp(
      <Routes>
        <Route path="/br/pr/:id" element={<PrDetailPage />} />
      </Routes>,
      '/br/pr/p1',
    );
    await user.click(await screen.findByRole('button', { name: 'Edit' }));
    const qty = await screen.findByLabelText('Quantity');
    await user.clear(qty);
    await user.type(qty, '120');
    await user.click(screen.getByRole('button', { name: 'Save draft' }));
    await screen.findByText('Saved.');
    expect(seen[0]).toMatchObject({ lines: [{ item: 'i1', qty: '120' }] });
  });
});
