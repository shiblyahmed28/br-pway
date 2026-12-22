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
};
const doc = {
  ...head,
  status: 'IN_APPROVAL',
  can_approve: true,
  waiting_on: [],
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
    expect(screen.queryByRole('button', { name: 'New requisition' })).not.toBeInTheDocument();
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
