import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { meFixture, perm, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import ReportsPage from './ReportsPage';
import ScheduleSection from './ScheduleSection';

const report = {
  code: 'reorder_out_of_stock',
  group: 'stock',
  name_bn: 'রিঅর্ডার ও মজুদ শেষ',
  name_en: 'Reorder and out of stock',
  desc_bn: 'x',
  desc_en: 'Items below the reorder level',
  filters: [],
  formats: ['json', 'pdf', 'xlsx', 'docx'],
};
const row = {
  id: 's1',
  report_code: report.code,
  report_bn: report.name_bn,
  report_en: report.name_en,
  fmt: 'xlsx',
  frequency: 'WEEKLY',
  weekday: 0,
  day_of_month: 1,
  params: {},
  active: true,
  last_sent_on: null,
  last_status: '',
};

function serve(permissions: string[]) {
  serveMe(meFixture({ permissions: permissions.map((p) => perm(p)) }));
  server.use(
    http.get('*/api/v1/br/reports/catalogue/', () =>
      HttpResponse.json({ groups: ['stock'], reports: [report], stores: [] }),
    ),
  );
}

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('ScheduleSection', () => {
  it('is not shown to someone without the right to schedule', async () => {
    serve(['br.reports.view']);
    renderApp(<ReportsPage />);
    await screen.findByRole('article', { name: report.name_en });
    expect(screen.queryByRole('heading', { name: 'Reports by e-mail' })).not.toBeInTheDocument();
  });

  it('lists my schedules, adds one and mails one now', async () => {
    serve(['br.reports.view', 'br.reports.schedule']);
    const posted: unknown[] = [];
    const sent: string[] = [];
    server.use(
      http.get('*/api/v1/br/report-schedules/', () => HttpResponse.json({ results: [row] })),
      http.post('*/api/v1/br/report-schedules/', async ({ request }) => {
        posted.push(await request.json());
        return HttpResponse.json(row, { status: 201 });
      }),
      http.post('*/api/v1/br/report-schedules/:id/send/', ({ params }) => {
        sent.push(String(params.id));
        return HttpResponse.json(row);
      }),
    );
    const user = userEvent.setup();
    renderApp(<ReportsPage />);
    expect(await screen.findByRole('heading', { name: 'Reports by e-mail' })).toBeInTheDocument();
    expect(await screen.findByText('Every Monday')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: `Mail now ${report.name_en}` }));
    expect(sent).toEqual(['s1']);
    // the Add button stays off until a report is picked, then it sends what was chosen
    const add = screen.getByRole('button', { name: 'Add schedule' });
    expect(add).toBeDisabled();
    await user.click(screen.getByRole('combobox', { name: 'Report' }));
    await user.click(await screen.findByTitle(report.name_en));
    await user.click(add);
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]).toMatchObject({ report_code: report.code, frequency: 'WEEKLY', fmt: 'pdf' });
  });

  it('offers the person picker only with the right to schedule for others', async () => {
    serve(['br.reports.view', 'br.reports.schedule']);
    server.use(http.get('*/api/v1/br/report-schedules/', () => HttpResponse.json({ results: [] })));
    const first = renderApp(<ReportsPage />);
    await screen.findByRole('heading', { name: 'Reports by e-mail' });
    expect(screen.queryByLabelText('For another person')).not.toBeInTheDocument();
    first.unmount();
    serve(['br.reports.view', 'br.reports.schedule', 'br.reports.schedule_others']);
    renderApp(<ReportsPage />);
    expect(await screen.findByLabelText('For another person')).toBeInTheDocument();
  });

  it('keeps the store, pool, grade and search chosen above the cards', async () => {
    serve(['br.reports.view', 'br.reports.schedule']);
    server.use(http.get('*/api/v1/br/report-schedules/', () => HttpResponse.json({ results: [] })));
    const posted: unknown[] = [];
    server.use(
      http.post('*/api/v1/br/report-schedules/', async ({ request }) => {
        posted.push(await request.json());
        return HttpResponse.json(row, { status: 201 });
      }),
    );
    const user = userEvent.setup();
    renderApp(
      <ScheduleSection
        reports={[report]}
        filters={{ pool: 'IMP', q: 'rail', from: '2026-01-01' }}
      />,
    );
    expect(await screen.findByText(/keep these filters: IMP, rail/)).toBeInTheDocument();
    await user.click(screen.getByRole('combobox', { name: 'Report' }));
    await user.click(await screen.findByTitle(report.name_en));
    await user.click(screen.getByRole('button', { name: 'Add schedule' }));
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]).toMatchObject({ params: { pool: 'IMP', q: 'rail' } }); // a date range is never kept
    expect((posted[0] as { params: object }).params).not.toHaveProperty('from');
  });

  it('asks for the employee list only when the person may schedule for others', async () => {
    const asked: string[] = [];
    const watch = http.get('*/api/v1/br/employees/', ({ request }) => {
      asked.push(request.url);
      return HttpResponse.json({ count: 0, results: [] });
    });
    serve(['br.reports.view', 'br.reports.schedule']);
    server.use(
      watch,
      http.get('*/api/v1/br/reports/schedules/', () => HttpResponse.json([])),
    );
    renderApp(<ReportsPage />);
    await screen.findByRole('heading', { name: 'Reports by e-mail' });
    expect(asked).toEqual([]); // a person without the "others" right never calls the HR list (it would be a 403)
  });
});
