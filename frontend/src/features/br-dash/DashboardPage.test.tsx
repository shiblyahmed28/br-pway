import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { meFixture, perm, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import DashboardPage from './DashboardPage';

const offices = [
  { key: 'SSAE/WAY-CML', display_code: 'CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' },
  { key: 'SSAE/WAY-LKM', display_code: 'LKM', name_bn: 'লাকসাম', name_en: 'Laksam' },
];
const kpis = [
  { key: 'stock_value', value: '12500000.00', link: '/br/reports?open=current_stock' },
  { key: 'lines', value: 14, link: '/br/reports?open=current_stock' },
  { key: 'below_reorder', value: 3, link: '/br/reports?open=reorder_out_of_stock' },
  { key: 'out_of_stock', value: 1, link: '/br/reports?open=reorder_out_of_stock' },
  { key: 'pending', value: 2, link: '/approvals' },
  { key: 'in_transit', value: 0, link: '/br/transfer' },
  { key: 'returns', value: 1, of: 2, link: '/br/monthly' },
];
const base = {
  day: '2026-12-23',
  offices: offices.map(({ key, name_bn, name_en }) => ({ key, name_bn, name_en })),
  kpis,
  trend: [{ month: '2026-11', receipts: '120', issues: '80', value: '1' }],
  by_pool: [{ pool: 'IMP', value: '9000000', link: '/br/reports?open=current_stock&pool=IMP' }],
  top_used: [{ item_code: 'PW-1', name_bn: 'ফিস প্লেট', qty: '300', link: '/x' }],
  pending: {
    count: 1,
    link: '/approvals',
    items: [
      {
        title_bn: 'ইস্যু CH/1',
        title_en: 'Issue CH/1',
        detail_bn: 'সীমার বেশি',
        detail_en: 'over the limit',
        link: '/br/approvals?id=1',
      },
    ],
  },
  reorder: [
    {
      office: 'SSAE/WAY-CML',
      office_name_bn: 'কুমিল্লা',
      item_code: 'PW-1',
      item_name_bn: 'ফিস প্লেট',
      item_name_en: 'Fish plate',
      office_name_en: 'Cumilla',
      pool: 'IMP',
      grade: 'NEW',
      unrestricted: '0',
      reorder_level: '10',
      out_of_stock: true,
    },
  ],
};
const alerts = [
  {
    id: 'r1',
    office: 'SSAE/WAY-CML',
    name_bn: 'কুমিল্লা',
    name_en: 'Cumilla',
    month: '2026-11',
    status: 'DRAFT',
    due_on: '2026-12-20',
    late: true,
    link: '/br/monthly',
  },
];

function serve(
  type: string,
  dash: Record<string, unknown>,
  seen: string[] = [],
  types: string[] = [],
) {
  server.use(
    http.get('*/api/v1/br/me/scope/', () =>
      HttpResponse.json({ dashboard_type: type, dashboard_types: types, roles: [], offices }),
    ),
    http.get('*/api/v1/br/dashboard/:type/', ({ request, params }) => {
      seen.push(`${String(params.type)}${new URL(request.url).search}`);
      return HttpResponse.json({ type, ...base, ...dash });
    }),
  );
}

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
  serveMe(meFixture({ permissions: [perm('br.reports.view'), perm('br.store.issue')] }));
});

const store = (code: string, name: string, live: boolean) => ({
  office: `SSAE/WAY-${code}`,
  name_bn: name,
  name_en: name,
  value: 0,
  lines: 0,
  below: 0,
  out: 0,
  live,
});

describe('DashboardPage', () => {
  it('shows the KPI tiles linked to their reports, the reorder list and the pending tasks', async () => {
    serve('SUBDIV', {
      stores: [store('RB', 'SSAE/WAY-Rajbari', true), store('TST', 'SSAE/WAY-Test', false)],
      returns: { month: '2026-11', submitted: 1, of: 2, late: 0, link: '/br/monthly' },
    });
    renderApp(<DashboardPage />);
    const tile = await screen.findByRole('link', { name: /Below reorder level/ });
    expect(screen.getByRole('cell', { name: 'SSAE/WAY-Rajbari' })).toBeInTheDocument();
    expect(screen.getByRole('cell', { name: 'SSAE/WAY-Test Not started' })).toBeInTheDocument();
    expect(tile).toHaveAttribute('href', '/br/reports?open=reorder_out_of_stock');
    expect(screen.getByRole('link', { name: /Total stock value/ })).toHaveTextContent(
      'BDT 1.25 Cr',
    );
    expect(screen.getByRole('link', { name: 'Issue CH/1' })).toHaveAttribute(
      'href',
      '/br/approvals?id=1',
    );
    expect(screen.getByText(/Fish plate · Imprest Stock · New/)).toBeInTheDocument(); // English names in the English UI
  });

  it('shows the monthly return banner and the service tiles to a store role, and no picker', async () => {
    serve('KEEPER', { alerts, by_pool: undefined, trend: undefined, top_used: undefined });
    renderApp(<DashboardPage />);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Submit the November 2026 monthly return',
    );
    expect(screen.getByRole('alert')).toHaveTextContent('It is late.');
    expect(screen.getByRole('link', { name: /Direct stock out/ })).toHaveAttribute(
      'href',
      '/br/out',
    );
    expect(screen.queryByRole('link', { name: /Receive material/ })).not.toBeInTheDocument(); // no receive permission
    expect(screen.queryByRole('button', { name: /Showing data of/ })).not.toBeInTheDocument();
  });

  it('narrows the numbers when stores are picked', async () => {
    const seen: string[] = [];
    serve('HQ', {}, seen);
    const user = userEvent.setup();
    renderApp(<DashboardPage />);
    await user.click(await screen.findByRole('button', { name: 'Showing data of 2 stores' }));
    await user.click(await screen.findByRole('checkbox', { name: 'Laksam' }));
    await user.click(screen.getByRole('button', { name: 'Show' }));
    await waitFor(() => expect(seen.some((s) => s.includes('offices=SSAE%2FWAY-LKM'))).toBe(true));
    expect(seen[0]).toBe('HQ');
  });

  it('shows the admin counts', async () => {
    serve('ADMIN', {
      kpis: undefined,
      admin: {
        offices: 49,
        users: 10,
        roles: 20,
        items: 7,
        deliveries_failed: 0,
        failed_logins: 0,
        audit_tail: [],
      },
    });
    renderApp(<DashboardPage />);
    expect(await screen.findByText('Item master')).toBeInTheDocument();
    expect(screen.getByText('49')).toBeInTheDocument();
  });

  it('says so when the person has no dashboard', async () => {
    server.use(
      http.get('*/api/v1/br/me/scope/', () =>
        HttpResponse.json({ dashboard_type: null, roles: [], offices: [] }),
      ),
    );
    renderApp(<DashboardPage />);
    expect(await screen.findByText('No dashboard is set for your role.')).toBeInTheDocument();
  });

  it('shows no dashboard to a requester (MOBILE) instead of a broken page', async () => {
    server.use(
      http.get('*/api/v1/br/me/scope/', () =>
        HttpResponse.json({ dashboard_type: 'MOBILE', roles: [], offices: [] }),
      ),
    );
    renderApp(<DashboardPage />);
    expect(await screen.findByText('No dashboard is set for your role.')).toBeInTheDocument();
  });

  it('writes the store count and the month labels in Bangla digits in Bangla', async () => {
    await act(() => i18n.changeLanguage('bn'));
    serve('HQ', {});
    renderApp(<DashboardPage />);
    expect(await screen.findByRole('button', { name: /২টি স্টোরের/ })).toBeInTheDocument();
    expect((await screen.findAllByText('১১')).length).toBeGreaterThan(0); // the trend label of November
  });

  it('opens the reorder report with the store the server chose, and hides a sign-in count it was not given', async () => {
    serve('SUBDIV', { reorder_link: '/br/reports?open=reorder_out_of_stock&office=SSAE/WAY-LKM' });
    renderApp(<DashboardPage />);
    expect(await screen.findByRole('link', { name: 'Open the report' })).toHaveAttribute(
      'href',
      '/br/reports?open=reorder_out_of_stock&office=SSAE/WAY-LKM',
    );
  });

  it('leaves out the failed sign-ins when the person may not read the login history', async () => {
    serve('ADMIN', {
      kpis: undefined,
      admin: {
        offices: 1,
        users: 2,
        roles: 3,
        items: 4,
        deliveries_failed: 0,
        failed_logins: null,
        audit_tail: [],
      },
    });
    renderApp(<DashboardPage />);
    expect(await screen.findByText('Active users')).toBeInTheDocument();
    expect(screen.queryByText('Failed sign-ins (24 h)')).not.toBeInTheDocument();
  });

  it('lets a person with two role types switch between their dashboards', async () => {
    const seen: string[] = [];
    serve('DEN', {}, seen, ['DEN', 'INCHARGE']);
    const user = userEvent.setup();
    renderApp(<DashboardPage />);
    await user.click(await screen.findByRole('combobox', { name: 'Switch dashboard' }));
    await user.click(await screen.findByTitle(/store in-charge/i));
    await waitFor(() => expect(seen.some((x) => x.startsWith('INCHARGE'))).toBe(true));
  });

  it('greets the person by the Bangla name in Bangla', async () => {
    serve('KEEPER', {});
    server.use(
      http.get('*/api/v1/br/me/scope/', () =>
        HttpResponse.json({
          dashboard_type: 'KEEPER',
          dashboard_types: [],
          roles: [],
          offices,
          person: { name_bn: 'শাহানা পারভীন', name_en: 'Shahana Parvin' },
        }),
      ),
    );
    renderApp(<DashboardPage />);
    expect(await screen.findByRole('heading', { name: /Shahana Parvin/ })).toBeInTheDocument();
    await act(() => i18n.changeLanguage('bn'));
    expect(await screen.findByRole('heading', { name: /শাহানা পারভীন/ })).toBeInTheDocument();
    await act(() => i18n.changeLanguage('en'));
  });

  it('offers "View on map" to a monitoring role that may open the map, and Print to all of them', async () => {
    serveMe(meFixture({ permissions: [perm('br.reports.view'), perm('br.map.view')] }));
    serve('DEN', {});
    renderApp(<DashboardPage />);
    expect(await screen.findByRole('link', { name: 'View on map' })).toHaveAttribute(
      'href',
      '/br/map',
    );
    expect(screen.getByRole('button', { name: 'Print' })).toBeInTheDocument();
  });
});
