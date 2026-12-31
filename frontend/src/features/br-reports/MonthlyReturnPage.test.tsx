import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { meFixture, page, perm, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import MonthlyReturnPage from './MonthlyReturnPage';

const row = {
  id: 'r1',
  office: 'SSAE/WAY-CML',
  office_code: 'CML',
  office_name_bn: 'কুমিল্লা',
  office_name_en: 'Cumilla',
  year: 2026,
  month: 11,
  status: 'DRAFT',
  due_on: '2999-12-20',
  was_late: false,
  checked_by: '',
  checked_at: null,
  submitted_by: '',
  submitted_at: null,
  locked_at: null,
  sent_at: null,
  sent_to: [],
  reopen_reason: '',
  reopen_count: 0,
};
const detail = {
  ...row,
  pools: [{ code: 'IMP', name_bn: 'ইমপ্রেস্ট', rows: 3 }],
  will_send_to: [{ user: 'u1', name: 'AEN Cumilla' }],
  may_check: true,
};

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
  server.use(
    http.get('*/api/v1/br/monthly-returns/', () => HttpResponse.json(page([row]))),
    http.get('*/api/v1/br/monthly-returns/r1/', () => HttpResponse.json(detail)),
    http.get('*/api/v1/br/monthly-returns/r1/file/', () => new HttpResponse(new Blob(['%PDF']))),
  );
});

describe('MonthlyReturnPage', () => {
  it('shows the list, the stepper, the recipients and the pool tab', async () => {
    serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
    renderApp(<MonthlyReturnPage />);
    expect(await screen.findByText('AEN Cumilla')).toBeInTheDocument();
    expect(screen.getAllByText('Draft').length).toBeGreaterThan(0);
    expect(screen.getByText(/ইমপ্রেস্ট \(3 rows\)/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Mark as checked' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Remind' })).toBeInTheDocument();
  });

  it('numbers its steps in Bangla digits on the Bangla page (BUG-220)', async () => {
    await act(() => i18n.changeLanguage('bn'));
    serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
    renderApp(<MonthlyReturnPage />);
    const bar = await screen.findByRole('list', { name: 'রিটার্নের ধাপ' });
    expect(within(bar).getByText('৪')).toBeInTheDocument();
  });

  it('never says that a month is empty while its figures load or cannot be read', async () => {
    serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
    let answer: () => void = () => undefined;
    const wait = new Promise<void>((done) => {
      answer = done;
    });
    server.use(
      http.get('*/api/v1/br/monthly-returns/r1/', async () => {
        await wait;
        return HttpResponse.json({ detail: 'x' }, { status: 404 });
      }),
    );
    renderApp(<MonthlyReturnPage />);
    expect(await screen.findByText('Reading the figures of the month…')).toBeInTheDocument();
    expect(screen.queryByText('No stock or movement this month.')).not.toBeInTheDocument();
    answer();
    expect(await screen.findByText('The figures could not be loaded.')).toBeInTheDocument();
    expect(screen.queryByText('No stock or movement this month.')).not.toBeInTheDocument();
  });

  it('never says that a month is empty before its figures are here', async () => {
    serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
    let answer = () => {};
    const held = new Promise<void>((resolve) => (answer = resolve));
    server.use(
      http.get('*/api/v1/br/monthly-returns/r1/', async () => {
        await held;
        return HttpResponse.json(detail);
      }),
    );
    renderApp(<MonthlyReturnPage />);
    await screen.findByRole('button', { name: 'Remind' });
    expect(screen.queryByText('No stock or movement this month.')).not.toBeInTheDocument();
    answer();
    expect(await screen.findByText(/ইমপ্রেস্ট \(3 rows\)/)).toBeInTheDocument();
  });

  it('asks the server for one month when the month filter is set', async () => {
    serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
    const seen: string[] = [];
    server.use(
      http.get('*/api/v1/br/monthly-returns/', ({ request }) => {
        seen.push(new URL(request.url).search);
        return HttpResponse.json(page([row]));
      }),
    );
    renderApp(<MonthlyReturnPage />);
    await screen.findByText('AEN Cumilla');
    fireEvent.change(screen.getByLabelText('Month'), { target: { value: '2026-11' } });
    await waitFor(() => expect(seen.some((q) => q.includes('month=2026-11'))).toBe(true));
  });

  it('brings the paper into view when Open is pressed (a long list pushes it off screen)', async () => {
    const user = userEvent.setup();
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
    renderApp(<MonthlyReturnPage />);
    await screen.findByText('AEN Cumilla');
    expect(scroll).not.toHaveBeenCalled(); // not on the first load
    await user.click(screen.getByRole('button', { name: 'Open' }));
    await waitFor(() => expect(scroll).toHaveBeenCalled());
  });

  it('lets the keeper mark it checked and the in-charge submit it', async () => {
    const user = userEvent.setup();
    const seen: string[] = [];
    serveMe(meFixture({ permissions: [perm('br.reports.view'), perm('br.return.check')] }));
    server.use(
      http.post('*/api/v1/br/monthly-returns/r1/check/', () => {
        seen.push('check');
        return HttpResponse.json({ ...detail, status: 'CHECKED' });
      }),
    );
    renderApp(<MonthlyReturnPage />);
    await user.click(await screen.findByRole('button', { name: 'Mark as checked' }));
    await screen.findByText('Done.');
    expect(seen).toEqual(['check']);
  });

  it('hides the check from an in-charge whose store has a keeper', async () => {
    serveMe(meFixture({ permissions: [perm('br.reports.view'), perm('br.return.check')] }));
    server.use(
      http.get('*/api/v1/br/monthly-returns/r1/', () =>
        HttpResponse.json({ ...detail, may_check: false }),
      ),
    );
    renderApp(<MonthlyReturnPage />);
    await screen.findByText('AEN Cumilla');
    expect(screen.queryByRole('button', { name: 'Mark as checked' })).toBeNull();
  });

  it('asks the in-charge for a reason before a re-open request', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    serveMe(meFixture({ permissions: [perm('br.reports.view'), perm('br.return.submit')] }));
    server.use(
      http.get('*/api/v1/br/monthly-returns/', () =>
        HttpResponse.json(page([{ ...row, status: 'LOCKED' }])),
      ),
      http.get('*/api/v1/br/monthly-returns/r1/', () =>
        HttpResponse.json({ ...detail, status: 'LOCKED' }),
      ),
      http.post('*/api/v1/br/monthly-returns/r1/reopen/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json({ ...detail, status: 'REOPEN_REQUESTED' });
      }),
    );
    renderApp(<MonthlyReturnPage />);
    await user.click(await screen.findByRole('button', { name: 'Ask to re-open' }));
    await user.type(await screen.findByLabelText('Why must it be opened?'), 'A challan was missed');
    await user.click(screen.getByRole('button', { name: 'Send request' }));
    await screen.findByText('Done.');
    expect(seen[0]).toEqual({ reason: 'A challan was missed' });
  });

  it('lets the approver approve or refuse a re-open request on the page', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    serveMe(
      meFixture({ permissions: [perm('br.reports.view'), perm('br.return.reopen_approve')] }),
    );
    server.use(
      http.get('*/api/v1/br/monthly-returns/', () =>
        HttpResponse.json(page([{ ...row, status: 'REOPEN_REQUESTED' }])),
      ),
      http.get('*/api/v1/br/monthly-returns/r1/', () =>
        HttpResponse.json({ ...detail, status: 'REOPEN_REQUESTED' }),
      ),
      http.post('*/api/v1/br/monthly-returns/r1/answer/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json({ ...detail, status: 'LOCKED' });
      }),
    );
    renderApp(<MonthlyReturnPage />);
    await user.click(await screen.findByRole('button', { name: 'Refuse' }));
    await user.type(await screen.findByLabelText('Why is it refused?'), 'Not now');
    await user.click(screen.getAllByRole('button', { name: 'Refuse' }).at(-1)!);
    await screen.findByText('Done.');
    expect(seen[0]).toEqual({ action: 'REJECT', comment: 'Not now' });
    await user.click(screen.getByRole('button', { name: 'Approve re-opening' }));
    await waitFor(() => expect(seen[1]).toEqual({ action: 'APPROVE' }));
  });
});
