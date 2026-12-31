import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import ReceiptsPage from './ReceiptsPage';

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('ReceiptsPage', () => {
  it('lists the sources of the store and marks one finished', async () => {
    const user = userEvent.setup();
    let body: unknown;
    server.use(
      http.get('*/api/v1/br/stock-in/', () => HttpResponse.json({ count: 0, results: [] })),
      http.get('*/api/v1/br/stock-in/stores/', () =>
        HttpResponse.json([{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }]),
      ),
      http.get('*/api/v1/br/stock-in/batches/', () =>
        HttpResponse.json({
          results: [
            {
              id: 'b1',
              kind: 'PROJECT',
              title_bn: 'ডুয়েল গেজ',
              reference_no: 'C-32',
              date: null,
              is_active: true,
              receipts: 2,
            },
          ],
        }),
      ),
      http.patch('*/api/v1/br/stock-in/batches/b1/', async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({});
      }),
    );
    renderApp(<ReceiptsPage />);
    expect(await screen.findByText('ডুয়েল গেজ')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Finish' }));
    await waitFor(() => expect(body).toEqual({ is_active: false }));
  });

  it('lists the receipts, opens one with its lines and offers print only when posted', async () => {
    const user = userEvent.setup();
    server.use(
      http.get('*/api/v1/br/stock-in/', () =>
        HttpResponse.json({
          count: 2,
          next: null,
          previous: null,
          results: [
            {
              id: 'r1',
              stage: 'POSTED',
              kind: 'DIRECT',
              office: 'SSAE/WAY-CML',
              number: 'SI/1',
              received_on: '2026-12-17',
              late_remark: { bn: 'বিলম্বিত এন্ট্রি', en: 'late entry, 17 December 2026' },
              from_whom: 'Supplier',
              voucher_no: 'V-1',
            },
            {
              id: 'r2',
              stage: 'DRAFT',
              kind: 'DIRECT',
              office: 'SSAE/WAY-CML',
              number: '',
              received_on: '2026-12-18',
              late_remark: { bn: '', en: '' },
              from_whom: 'Other',
              voucher_no: '',
              note: 'wrong rate',
            },
          ],
        }),
      ),
      http.get('*/api/v1/br/stock-in/r1/', () =>
        HttpResponse.json({
          id: 'r1',
          number: 'SI/1',
          received_on: '2026-12-17',
          late_reason: 'The papers came late',
          from_whom: 'Supplier',
          voucher_no: 'V-1',
          pr_ref: '',
          lines: [
            {
              line_no: 1,
              item_code: 'PW-1',
              item_name_bn: 'ফিস প্লেট',
              item_name_en: 'Fish plate',
              pool: 'IMP',
              grade: 'NEW',
              qty: '10',
              uom: 'NOS',
              rate: '25',
            },
          ],
          attachments: [{ id: 'a1', name: 'challan.pdf', size: 10 }],
        }),
      ),
    );
    renderApp(<ReceiptsPage />);
    expect(await screen.findByText('SI/1')).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Print receipt' })).toHaveLength(1);
    expect(screen.getByText('Reason: wrong rate')).toBeInTheDocument(); // BUG-210
    expect(screen.getByRole('link', { name: 'Correct and send again' })).toHaveAttribute(
      'href',
      '/br/in?paper=r2',
    );
    expect(screen.getByText('17/12/2026')).toBeInTheDocument();
    expect(screen.getByText('late entry, 17 December 2026')).toBeInTheDocument();
    await user.click(screen.getAllByRole('button', { name: 'Open' })[0] as HTMLElement);
    expect(await screen.findByText('PW-1 · Fish plate')).toBeInTheDocument();
    expect(screen.getByText('challan.pdf')).toBeInTheDocument();
    expect(screen.getByText(/Reason for the late entry: The papers came late/)).toBeInTheDocument();
  });
});
