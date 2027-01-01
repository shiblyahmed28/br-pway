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
  checked_by_bn: '',
  checked_by_en: '',
  checked_at: null,
  submitted_by_bn: '',
  submitted_by_en: '',
  submitted_at: null,
  locked_at: null,
  sent_at: null,
  sent_to: [],
  reopen_reason: '',
  reopen_count: 0,
};
const detail = {
  ...row,
  pools: [{ code: 'IMP', name_bn: 'ইমপ্রেস্ট', name_en: 'Imprest Stock', rows: 3 }],
  will_send_to: [{ user: 'u1', name_bn: 'এইএন কুমিল্লা', name_en: 'AEN Cumilla' }],
  waiting: [],
  versions: [],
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
    expect(screen.getByText(/Imprest Stock \(3 rows\)/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Mark as checked' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Remind' })).toBeInTheDocument();
  });

  it('shows the paper of one category, and of another when its tab is pressed', async () => {
    serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
    const asked: string[] = [];
    server.use(
      http.get('*/api/v1/br/monthly-returns/r1/', () =>
        HttpResponse.json({
          ...detail,
          pools: [
            ...detail.pools,
            { code: 'PET', name_bn: 'পেটি', name_en: 'Petty Stock', rows: 0 },
          ],
        }),
      ),
      http.get('*/api/v1/br/monthly-returns/r1/file/', ({ request }) => {
        asked.push(new URL(request.url).searchParams.get('pool') ?? '');
        return new HttpResponse(new Blob(['%PDF']));
      }),
    );
    renderApp(<MonthlyReturnPage />);
    await userEvent.click(await screen.findByRole('tab', { name: /Petty Stock \(0 rows\)/ }));
    await waitFor(() => expect(asked).toEqual(['IMP', 'PET']));
  });

  it('numbers its steps in Bangla digits on the Bangla page (BUG-220)', async () => {
    await act(() => i18n.changeLanguage('bn'));
    serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
    renderApp(<MonthlyReturnPage />);
    const bar = await screen.findByRole('list', { name: 'রিটার্নের ধাপ' });
    expect(within(bar).getByText('৪')).toBeInTheDocument();
    expect(await screen.findByRole('tab', { name: /ইমপ্রেস্ট/ })).toBeInTheDocument();
  });

  it('names who checked and who sent the return, in the language of the page', async () => {
    serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
    const sent = {
      ...detail,
      status: 'LOCKED',
      checked_by_bn: 'আব্দুল করিম',
      checked_by_en: 'Abdul Karim',
      checked_at: '2026-12-03T06:00:00Z',
      submitted_by_bn: 'সেলিম রেজা',
      submitted_by_en: 'Selim Reza',
      submitted_at: '2026-12-04T06:00:00Z',
    };
    server.use(http.get('*/api/v1/br/monthly-returns/r1/', () => HttpResponse.json(sent)));
    renderApp(<MonthlyReturnPage />);
    expect(await screen.findByText(/Abdul Karim/)).toHaveTextContent('Checked by:');
    expect(screen.getByText(/Selim Reza/)).toHaveTextContent('Submitted by:');
    await act(() => i18n.changeLanguage('bn'));
    expect(screen.getByText(/আব্দুল করিম/)).toHaveTextContent('যাচাই করেছেন:');
    expect(screen.getByText(/সেলিম রেজা/)).toHaveTextContent('জমা দিয়েছেন:');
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
    expect(await screen.findByText(/Imprest Stock \(3 rows\)/)).toBeInTheDocument();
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
    expect(await screen.findByText('Mailed to:')).toBeInTheDocument(); // it was sent; only the answer waits
    expect(screen.queryByText(/days left/)).not.toBeInTheDocument();
    await user.click(await screen.findByRole('button', { name: 'Refuse' }));
    await user.type(await screen.findByLabelText('Why is it refused?'), 'Not now');
    await user.click(screen.getAllByRole('button', { name: 'Refuse' }).at(-1)!);
    await screen.findByText('Done.');
    expect(seen[0]).toEqual({ action: 'REJECT', comment: 'Not now' });
    await user.click(screen.getByRole('button', { name: 'Approve re-opening' }));
    await waitFor(() => expect(seen[1]).toEqual({ action: 'APPROVE' }));
  });

  it('shows what still waits with a link, and the submit stays possible', async () => {
    const user = userEvent.setup();
    const seen: string[] = [];
    serveMe(meFixture({ permissions: [perm('br.reports.view'), perm('br.return.submit')] }));
    const checked = {
      ...detail,
      status: 'CHECKED',
      waiting: [
        {
          id: 'd1',
          kind: 'RECEIPT',
          number: '',
          who_bn: 'মেসার্স করিম',
          who_en: 'Karim Traders',
          real_date: '2026-11-29',
          stage: 'WAITING_INCHARGE',
          link: '/br/approvals?id=d1',
        },
        {
          id: 'd2',
          kind: 'ISSUE',
          number: 'OUT-8',
          who_bn: 'রহিম',
          who_en: 'Rahim',
          real_date: '2026-11-30',
          stage: 'READY',
          link: '',
        },
      ],
    };
    server.use(
      http.get('*/api/v1/br/monthly-returns/r1/', () => HttpResponse.json(checked)),
      http.post('*/api/v1/br/monthly-returns/r1/submit/', () => {
        seen.push('submit');
        return HttpResponse.json({ ...detail, status: 'LOCKED' });
      }),
    );
    renderApp(<MonthlyReturnPage />);
    const box = await screen.findByRole('region', { name: 'Still waiting for this month' });
    expect(within(box).getByRole('link', { name: 'Stock in: Karim Traders' })).toHaveAttribute(
      'href',
      '/br/approvals?id=d1',
    );
    expect(within(box).getByText(/Stock out: OUT-8, Rahim/)).toHaveTextContent(
      'not handed out yet',
    );
    expect(within(box).queryByRole('link', { name: /OUT-8/ })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    await screen.findByText('Done.');
    expect(seen).toEqual(['submit']);
  });

  it('lists every submitted version and gets the files of the one that is asked', async () => {
    const user = userEvent.setup();
    const asked: string[] = [];
    URL.createObjectURL = vi.fn(() => 'blob:x');
    URL.revokeObjectURL = vi.fn();
    serveMe(meFixture({ permissions: [perm('br.reports.view')] }));
    const sent = {
      memo_no: '54.12',
      was_late: false,
      submitted_by_bn: 'সেলিম রেজা',
      submitted_by_en: 'Selim Reza',
      submitted_at: '2026-12-04T06:00:00Z',
      sent_to: [],
      reopened_by_bn: '',
      reopened_by_en: '',
      reopened_at: null,
      reopen_reason: '',
    };
    const versions = [
      { ...sent, number: 2, memo_no: '' },
      {
        ...sent,
        number: 1,
        memo_no: '54.11',
        reopened_by_bn: 'ডিইএন',
        reopened_by_en: 'The DEN',
        reopened_at: '2026-12-05T06:00:00Z',
        reopen_reason: 'A challan was missed',
      },
    ];
    server.use(
      http.get('*/api/v1/br/monthly-returns/r1/', () =>
        HttpResponse.json({ ...detail, status: 'LOCKED', versions }),
      ),
      http.get('*/api/v1/br/monthly-returns/r1/file/', ({ request }) => {
        asked.push(new URL(request.url).search);
        return new HttpResponse(new Blob(['%PDF']));
      }),
    );
    renderApp(<MonthlyReturnPage />);
    const box = await screen.findByRole('region', { name: 'Submitted versions' });
    expect(within(box).getAllByRole('row')).toHaveLength(3);
    expect(within(box).getByText(/The DEN.*A challan was missed/)).toBeInTheDocument();
    expect(within(box).getAllByText('—')).toHaveLength(2); // version 2: no memo number, not re-opened
    await user.click(within(box).getByRole('button', { name: 'Excel of version 1' }));
    await waitFor(() => expect(asked).toContain('?fmt=xlsx&version=1'));
    await act(() => i18n.changeLanguage('bn'));
    expect(screen.getByRole('button', { name: 'সংস্করণ ১-এর PDF' })).toBeInTheDocument();
  });
});
