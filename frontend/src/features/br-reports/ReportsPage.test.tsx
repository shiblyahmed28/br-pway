import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { meFixture, perm, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import ReportsPage from './ReportsPage';

const report = {
  code: 'current_stock',
  group: 'stock',
  name_bn: 'বর্তমান মজুদ',
  name_en: 'Current stock',
  desc_bn: 'মজুদ',
  desc_en: 'Stock per store',
  filters: ['office'],
  formats: ['json', 'pdf', 'xlsx', 'docx'],
};

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
  serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
  server.use(
    http.get('*/api/v1/br/reports/catalogue/', () =>
      HttpResponse.json({
        groups: ['stock', 'transactions', 'forms'],
        reports: [report],
        stores: [{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }],
      }),
    ),
  );
});

describe('ReportsPage', () => {
  it('groups the cards, hiding a group with no report', async () => {
    renderApp(<ReportsPage />);
    const card = await screen.findByRole('article', { name: 'Current stock' });
    expect(within(card).getByRole('button', { name: 'Current stock XLSX' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Stock' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Transactions' })).not.toBeInTheDocument();
    const form = screen.getByRole('article', { name: 'Monthly return B.R.E/1730' });
    expect(within(form).getByRole('link', { name: 'Open' })).toHaveAttribute('href', '/br/monthly');
  });

  it('previews a report with the chosen store in the drawer', async () => {
    const user = userEvent.setup();
    const seen: string[] = [];
    server.use(
      http.get('*/api/v1/br/reports/current_stock/', ({ request }) => {
        seen.push(new URL(request.url).search);
        return HttpResponse.json({
          code: 'current_stock',
          title_bn: 'বর্তমান মজুদ',
          title_en: 'Current stock',
          note_bn: '',
          columns: [
            { key: 'item_code', bn: 'কোড', en: 'Code', kind: 'text' },
            { key: 'on_hand', bn: 'মোট', en: 'On hand', kind: 'qty' },
            { key: 'last_move', bn: 'শেষ', en: 'Last move', kind: 'date' },
          ],
          rows: [
            { item_code: 'PW-1', on_hand: 40, last_move: '2026-12-17' },
            { item_code: 'Subtotal A', on_hand: 41, subtotal: true },
          ],
          count: 1,
          totals: { on_hand: 40 },
        });
      }),
    );
    renderApp(<ReportsPage />);
    await user.click(await screen.findByRole('button', { name: 'Preview' }));
    expect(await screen.findByText('PW-1')).toBeInTheDocument();
    expect(screen.getAllByText('40')).toHaveLength(2); // the row and the total
    expect(screen.getByText('Subtotal A').closest('tr')).toHaveStyle({ fontWeight: 700 });
    expect(screen.getByText('17/12/2026')).toBeInTheDocument(); // a date is a date, not NaN
    expect(screen.getByText('Total')).toBeInTheDocument();
    expect(seen[0]).toBe('');
  });

  it('opens the report a dashboard tile names, with its store and search from the link', async () => {
    server.use(
      http.get('*/api/v1/br/reports/current_stock/', ({ request }) => {
        const q = new URL(request.url).searchParams;
        return HttpResponse.json({
          columns: [],
          rows: [],
          totals: {},
          title_bn: 'x',
          title_en: `store ${q.get('office')} q ${q.get('q')}`,
        });
      }),
    );
    renderApp(<ReportsPage />, '/br/reports?open=current_stock&office=SSAE/WAY-LKM&q=PW-1');
    expect(await screen.findByDisplayValue('PW-1')).toBeInTheDocument();
  });
});
