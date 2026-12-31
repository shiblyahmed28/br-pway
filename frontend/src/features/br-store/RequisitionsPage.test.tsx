import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { meFixture, perm, serveMe } from '@/test/fixtures';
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
      can_return: 0,
      free: 12,
      short: true,
      short_qty: 8,
      entitlement: [],
    },
  ],
  issues: [],
  returns: [],
  can_approve: true,
  status: [
    {
      key: 'sent',
      state: 'done',
      result: '',
      at: '2026-12-25T03:00:00Z',
      by_bn: 'আব্দুল করিম',
      by_en: 'Abdul Karim',
      reason: '',
    },
    { key: 'incharge', state: 'now', result: '', at: null, by_bn: '', by_en: '', reason: '' },
    { key: 'ready', state: 'next', result: '', at: null, by_bn: '', by_en: '', reason: '' },
  ],
  ready: null as null | { at: string; quantities: Record<string, string> },
  can_hand_out: false,
  in_charge: false,
  split: [] as { id: string; number: string; state: string }[],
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

function setup(path = '/br/requisitions') {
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
  renderApp(<RequisitionsPage />, path);
  return seen;
}

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('RequisitionsPage', () => {
  it('says so when the requisition of a link does not exist, and stops loading', async () => {
    server.use(
      http.get('*/api/v1/br/requisitions/gone/', () =>
        HttpResponse.json(
          { error: { code: 'not_found', message: 'Not found.', message_bn: 'পাওয়া যায়নি।' } },
          { status: 404 },
        ),
      ),
    );
    setup('/br/requisitions?id=gone');
    expect(await screen.findByRole('alert', {}, { timeout: 5000 })).toHaveTextContent('Not found');
  });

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

  it('shows a line above the limit and cuts it down to what may still be given', async () => {
    const user = userEvent.setup();
    const seen = setup();
    const limit = {
      item: 'i1',
      asked: '20',
      used: '25',
      left: '5',
      over: true,
      why: ['month'],
      rule: {
        by: 'person',
        post: '',
        of: 'item',
        every_store: false,
        per_issue: null,
        per_month: '30',
      },
    };
    server.use(
      http.get('*/api/v1/br/requisitions/r1/', () =>
        HttpResponse.json({ ...DOC, lines: [{ ...DOC.lines[0], limit }] }),
      ),
    );
    await user.click(await screen.findByTestId('req-row-REQ/0001'));
    expect(await screen.findByTestId('limit')).toHaveTextContent(
      'Own limit: 30 per month · drawn this month 25 · can be issued now 5',
    );
    expect(screen.getByText(/the AEN\/SAEN decides too/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Cut to 5 PW-1' }));
    await user.click(screen.getByRole('button', { name: 'Approve' }));
    await waitFor(() => expect(seen[0]).toMatchObject({ quantities: { '1': '5' } }));
  });

  it('puts the items ready, and the code of the SSAE lets them go', async () => {
    const user = userEvent.setup();
    const seen: [string, unknown][] = [];
    setup();
    let now = { ...DOC, state: 'APPROVED', can_approve: false, can_hand_out: true };
    server.use(
      http.get('*/api/v1/br/requisitions/r1/', () => HttpResponse.json(now)),
      http.post('*/api/v1/br/requisitions/r1/:step/', async ({ request, params }) => {
        const body = (await request.json()) as { codes?: { incharge: { code: string } } };
        const step = String(params.step);
        seen.push([step, body]);
        if (step === 'ready') now = { ...now, ready: { at: '', quantities: { '1': '7' } } };
        if (step === 'otp')
          return HttpResponse.json({
            ...now,
            otp: {
              otp_required: true,
              challenges: {
                incharge: { challenge_id: 'c1', channel: 'sms', masked_target: '017' },
              },
            },
          });
        if (step === 'confirm' && body.codes?.incharge.code !== '123456')
          return HttpResponse.json(
            { error: { code: 'validation_failed', message: 'The code is wrong.' } },
            { status: 400 },
          );
        return HttpResponse.json({ ...now, made: { id: 'm1', challan_no: 'CH/1' } });
      }),
    );
    await user.click(await screen.findByTestId('req-row-REQ/0001'));
    await user.type(await screen.findByLabelText('Ready now PW-1'), '7');
    await user.click(screen.getByRole('button', { name: 'Items are ready, tell the requester' }));
    const ready = await screen.findByTestId('req-ready');
    expect(ready).toHaveTextContent('Fish plate · 7 NOS');
    expect(screen.queryByRole('button', { name: 'Not my instruction' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Change what is ready' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Issue with OTP' }));
    const box = await screen.findByLabelText('Code of the SSAE');
    await user.type(box, '000000');
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(await screen.findByText('The code is wrong.')).toBeInTheDocument();
    await user.clear(box);
    await user.type(box, '123456');
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(await screen.findByTestId('challan-no')).toHaveTextContent('CH/1');
    expect(seen.map((x) => x[0])).toEqual(['ready', 'otp', 'confirm', 'confirm']);
    expect(seen[0]?.[1]).toEqual({ quantities: { '1': '7' } });
    expect(seen[3]?.[1]).toEqual({ codes: { incharge: { challenge_id: 'c1', code: '123456' } } });
  });

  it('issues at once where no code is asked, and lets the SSAE say it was not their instruction', async () => {
    const user = userEvent.setup();
    const seen: string[] = [];
    setup();
    const doc = {
      ...DOC,
      state: 'APPROVED',
      can_approve: false,
      can_hand_out: true,
      in_charge: true,
      ready: { at: '', quantities: { '1': '20' } },
    };
    server.use(
      http.get('*/api/v1/br/requisitions/r1/', () => HttpResponse.json(doc)),
      http.post('*/api/v1/br/requisitions/r1/:step/', ({ params }) => {
        seen.push(String(params.step));
        return HttpResponse.json({
          ...doc,
          otp: { otp_required: false },
          made: { id: 'm1', challan_no: 'CH/2' },
        });
      }),
    );
    await user.click(await screen.findByTestId('req-row-REQ/0001'));
    await user.click(await screen.findByRole('button', { name: 'Not my instruction' }));
    await user.click(await screen.findByRole('button', { name: 'OK' }));
    await waitFor(() => expect(seen).toEqual(['deny']));
    await user.click(screen.getByRole('button', { name: 'Issue with OTP' }));
    expect(await screen.findByTestId('challan-no')).toHaveTextContent('CH/2');
    expect(seen).toEqual(['deny', 'otp', 'confirm']);
  });

  it('shows who did what and when, the word for the stock, and leads to the other half', async () => {
    const user = userEvent.setup();
    setup();
    server.use(
      http.get('*/api/v1/br/requisitions/r1/', () =>
        HttpResponse.json({
          ...DOC,
          can_approve: false,
          lines: [{ ...DOC.lines[0], free: null, short: false, level: 'LOW' }],
          split: [{ id: 'r2', number: 'REQ/0002', state: 'APPROVED' }],
        }),
      ),
      http.get('*/api/v1/br/requisitions/r2/', () =>
        HttpResponse.json({ ...DOC, id: 'r2', number: 'REQ/0002', state: 'APPROVED' }),
      ),
    );
    await user.click(await screen.findByTestId('req-row-REQ/0001'));
    const line = await screen.findByRole('list', { name: 'Progress' });
    expect(line).toHaveTextContent(/Request sent.*Abdul Karim.*Waiting for the SSAE/);
    expect(screen.getByRole('cell', { name: 'Low' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /REQ\/0002/ }));
    expect(await screen.findByRole('heading', { name: /REQ\/0002/ })).toBeInTheDocument();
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

  it('lets the office write a requisition for a person and sends it', async () => {
    const user = userEvent.setup();
    serveMe(meFixture({ permissions: [perm('br.req.raise_for')] }));
    setup();
    const seen: unknown[] = [];
    const person = {
      id: 'p1',
      name_bn: 'করিম',
      name_en: 'Karim',
      mobile: '',
      designation_bn: 'মেট',
      designation_en: 'Mate',
    };
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () =>
        HttpResponse.json([{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }]),
      ),
      http.get('*/api/v1/br/direct-out/lookup/', () =>
        HttpResponse.json({
          gangs: [{ id: 'g1', number: '74', section_bn: '', section_en: '', members: [person] }],
          employees: [person],
          work_types: [{ id: 'w1', code: 'R', name_bn: 'রুটিন', name_en: 'Routine' }],
          needs_incharge: false,
          otp_required: false,
        }),
      ),
      http.get('*/api/v1/br/stock-in/items/', () =>
        HttpResponse.json([{ id: 'i9', code: 'PW-9', name_bn: 'রেল', name_en: 'Rail' }]),
      ),
      http.post('*/api/v1/br/requisitions/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json({ ...DOC, state: 'DRAFT' }, { status: 201 });
      }),
      http.post('*/api/v1/br/requisitions/r1/submit/', () => {
        seen.push('submit');
        return HttpResponse.json(DOC);
      }),
    );
    await user.click(await screen.findByRole('button', { name: 'New requisition (office)' }));
    const send = screen.getByRole('button', { name: 'Send for approval' });
    expect(send).toBeDisabled();
    await waitFor(() => expect(screen.getByLabelText('Item 1')).toBeInTheDocument());
    await user.click(screen.getByLabelText('Requested by'));
    await user.click(await screen.findByText('Karim — Mate'));
    await user.click(screen.getByLabelText('Work type'));
    await user.click(await screen.findByText('Routine'));
    await user.type(screen.getByLabelText(/^Description/), 'Joint repair');
    await user.click(screen.getByLabelText('Item 1'));
    await user.click(await screen.findByText('PW-9 · Rail'));
    await user.type(screen.getByLabelText('Quantity 1'), '5');
    await user.click(send);
    await waitFor(() => expect(seen).toHaveLength(2));
    expect(seen[0]).toMatchObject({
      office: 'SSAE/WAY-CML',
      via: 'OFFICE',
      requester: 'p1',
      gang: 'g1',
      work: { work_type: 'w1', description: 'Joint repair' },
      lines: [{ item: 'i9', qty: '5' }],
    });
    expect(await screen.findByTestId('req-detail')).toBeInTheDocument();
  });
});
