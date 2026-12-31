import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import ApprovalsPage from './ApprovalsPage';
import CurrentStockPage from './CurrentStockPage';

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

describe('CurrentStockPage', () => {
  it('lists the six states and sends the filter', async () => {
    const seen: string[] = [];
    server.use(
      http.get('*/api/v1/br/stock/', ({ request }) => {
        seen.push(new URL(request.url).search);
        return HttpResponse.json(
          page(
            [
              {
                office: 'SSAE/WAY-CML',
                office_name_bn: 'কুমিল্লা',
                office_name_en: 'Cumilla',
                item: 'i1',
                item_code: 'PW-1',
                item_name_bn: 'ফিস প্লেট',
                item_name_en: 'Fish plate',
                uom: 'NOS',
                pool: 'IMP',
                grade: 'NEW',
                gauge: 'NA',
                unrestricted: '950',
                reserved: '0',
                quality: '0',
                blocked: '50',
                returns: '0',
                in_transfer: '0',
                on_hand: '1000',
                sanction_scale: null,
                reorder_level: '2000',
                value: '10',
                below_reorder: true,
                out_of_stock: false,
              },
            ],
            {
              totals: {},
              offices: [{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }],
            },
          ),
        );
      }),
    );
    const user = userEvent.setup();
    renderApp(<CurrentStockPage />);
    expect(await screen.findByText(/PW-1 · Fish plate/)).toBeInTheDocument();
    expect(screen.getByText('Blocked')).toBeInTheDocument();
    await user.click(screen.getByRole('checkbox', { name: 'Below reorder level' }));
    await screen.findByText(/PW-1 · Fish plate/);
    expect(seen.some((s) => s.includes('below_reorder=true'))).toBe(true);
  });
});

describe('ApprovalsPage', () => {
  it('shows the waiting documents with a tab per type and answers one', async () => {
    const posted: unknown[] = [];
    server.use(
      http.get('*/api/v1/br/approvals/inbox/', () =>
        HttpResponse.json(
          page(
            [
              {
                id: 'a1',
                type: 'br_direct_out_tier',
                type_name_en: 'Direct out: over the limit',
                type_name_bn: 'সীমা অতিক্রম',
                number: '12',
                document_id: 'd1',
                office: 'SSAE/WAY-CML',
                office_name_bn: 'কুমিল্লা',
                office_name_en: 'Cumilla',
                detail_bn: '৭০০ বেশি',
                detail_en: '700 over',
                requester_bn: 'কিপার',
                requester_en: 'Keeper',
                why: { step: 1, of: 2, resolver: 'sub_division', mode: 'ANY_ONE' },
                waiting_minutes: 90,
                link: '/br/out/d1',
              },
            ],
            { counts: { br_direct_out_tier: 1 } },
          ),
        ),
      ),
      http.post('*/api/v1/br/approvals/a1/act/', async ({ request }) => {
        posted.push(await request.json());
        return HttpResponse.json({ id: 'a1', status: 'APPROVED' });
      }),
    );
    const user = userEvent.setup();
    renderApp(<ApprovalsPage />);
    expect(await screen.findByText('700 over')).toBeInTheDocument();
    expect(
      screen.getByRole('tab', { name: /Direct out: over the limit \(1\)/ }),
    ).toBeInTheDocument();
    expect(screen.getByText('Step 1 of 2')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Comment (kept with your answer)'), 'ok by me');
    await user.click(screen.getByRole('button', { name: 'Approve' }));
    await screen.findByText('Answered.');
    expect(posted[0]).toEqual({ action: 'APPROVE', comment: 'ok by me' });
  });

  it('opens the document a message points to and answers from there', async () => {
    const posted: unknown[] = [];
    const row = {
      id: 'a1',
      type: 'br_audit',
      type_name_en: 'Physical audit adjustment',
      type_name_bn: 'মজুদ যাচাই সমন্বয়',
      number: 'PV-1',
      document_id: 'd1',
      office: 'SSAE/WAY-CML',
      office_name_bn: 'কুমিল্লা',
      office_name_en: 'Cumilla',
      detail_bn: 'x',
      detail_en: 'x',
      requester_bn: 'কিপার',
      requester_en: 'Keeper',
      why: { step: 1, of: 1, resolver: '', mode: '' },
      waiting_minutes: 1,
      link: '',
    };
    server.use(
      http.get('*/api/v1/br/approvals/inbox/', () =>
        HttpResponse.json(page([row], { counts: { br_audit: 1 } })),
      ),
      http.get('*/api/v1/br/approvals/d1/', () =>
        HttpResponse.json({
          ...row,
          facts: [{ key: 'team', value_bn: 'করিম', value_en: 'Karim' }],
          papers: [{ id: 'p1', name: 'bill.pdf', size: 10 }],
          lines: [
            {
              item_code: 'PW-1',
              item_name_bn: 'প্লেট',
              item_name_en: 'Plate',
              qty: -2,
              uom: 'NOS',
              pool: 'IMP',
              grade: 'NEW',
              note: 'lost',
              system_qty: 10,
              counted_qty: 8,
            },
          ],
        }),
      ),
      http.post('*/api/v1/br/approvals/a1/act/', async ({ request }) => {
        posted.push(await request.json());
        return HttpResponse.json({ id: 'a1', status: 'APPROVED' });
      }),
    );
    const user = userEvent.setup();
    renderApp(<ApprovalsPage />, '/br/approvals?id=d1');
    const drawer = await screen.findByRole('dialog');
    expect(await within(drawer).findByText('Karim')).toBeInTheDocument();
    expect(within(drawer).getByText('Keeper')).toBeInTheDocument();
    expect(within(drawer).getByText('PW-1 · Plate')).toBeInTheDocument();
    expect(within(drawer).getByText('-2 NOS')).toBeInTheDocument();
    expect(within(drawer).getByRole('button', { name: 'bill.pdf' })).toBeInTheDocument();
    await user.click(within(drawer).getByRole('button', { name: 'Approve' }));
    await screen.findByText('Answered.');
    expect(posted).toHaveLength(1);
  });
});
