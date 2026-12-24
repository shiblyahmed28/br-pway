import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import RequisitionsPage from './RequisitionsPage';

const ROW = {
  id: 'r1',
  number: 'REQ/0001',
  state: 'PENDING_APPROVAL',
  office: 'SSAE/WAY-CML',
  via: 'APP',
  gang: '74',
  lines: 1,
  requester_bn: 'আব্দুল করিম',
  requester_en: 'Abdul Karim',
  submitted_at: null,
};
const DOC = {
  ...ROW,
  lines: [
    {
      line_no: 1,
      item: 'i1',
      item_code: 'PW-1',
      item_name_bn: 'ফিস প্লেট',
      item_name_en: 'Fish plate',
      uom: 'NOS',
      asked: 20,
      approved: 20,
      issued: 0,
      returned: 0,
      free: 12,
      short: true,
      entitlement: [],
    },
  ],
  issues: [],
  returns: [],
  can_approve: true,
  timeline: [{ at: '', action: 'submitted' }],
  work: {
    work_type_bn: '',
    work_type_en: 'Routine',
    line_side: [],
    km_from: null,
    km_to: null,
    description: 'Fix',
  },
  collector: null,
  purpose: '',
  decision_comment: '',
};

function setup() {
  const seen: unknown[] = [];
  server.use(
    http.get('*/api/v1/br/requisitions/', () =>
      HttpResponse.json({
        count: 1,
        next: null,
        previous: null,
        results: [ROW],
        counts: { pending: 1, to_issue: 0, done: 0, closed: 0, draft: 0 },
      }),
    ),
    http.get('*/api/v1/br/requisitions/r1/', () => HttpResponse.json(DOC)),
    http.get('*/api/v1/br/requisitions/r1/forward-targets/', () => HttpResponse.json([])),
    http.post('*/api/v1/br/requisitions/r1/approve/', async ({ request }) => {
      seen.push(await request.json());
      return HttpResponse.json({ ...DOC, state: 'APPROVED' });
    }),
  );
  renderApp(<RequisitionsPage />);
  return seen;
}

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('RequisitionsPage', () => {
  it('shows the tabs with counts, the shortage hint and approves with a lowered quantity', async () => {
    const user = userEvent.setup();
    const seen = setup();
    expect(
      await screen.findByRole('tab', { name: /Waiting for approval \(1\)/ }),
    ).toBeInTheDocument();
    await user.click(await screen.findByTestId('req-row-REQ/0001'));
    expect(await screen.findByText(/8 short/)).toBeInTheDocument();
    const link = screen.getByRole('link', { name: /transfer/i });
    const query = new URL(link.getAttribute('href') ?? '', 'http://x').searchParams;
    expect(query.get('qty')).toBe('8'); // the shortage; a requisition line has no grade, the form asks for it
    expect(query.get('requisition')).toBe('REQ/0001');
    await user.type(screen.getByLabelText('Approve PW-1'), '12');
    await user.click(screen.getByRole('button', { name: 'Approve' }));
    await screen.findByTestId('req-detail');
    expect(seen[0]).toMatchObject({ quantities: { '1': '12' } });
  });

  it('narrows the list by a typed word, and says so when nothing is left', async () => {
    const user = userEvent.setup();
    setup();
    expect(await screen.findByTestId('req-row-REQ/0001')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Search number or requester'), 'karim');
    expect(screen.getByTestId('req-row-REQ/0001')).toBeInTheDocument();
    await user.clear(screen.getByLabelText('Search number or requester'));
    await user.type(screen.getByLabelText('Search number or requester'), 'nobody');
    expect(screen.queryByTestId('req-row-REQ/0001')).not.toBeInTheDocument();
    expect(screen.getByText('No requisitions here.')).toBeInTheDocument();
  });
});
