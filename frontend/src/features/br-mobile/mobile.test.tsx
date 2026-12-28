import { act, cleanup, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { Outlet, useLocation } from 'react-router';
import i18n from '@/i18n';
import { isPhonePath, MobileShell } from '@/layouts/br/MobileShell';
import { meFixture, perm } from '@/test/fixtures';
import { renderPages } from '@/test/render';
import { server } from '@/test/server';
import { phoneLink, statusOf } from './words';

vi.mock('@/auth/AuthProvider', () => ({
  useAuth: () => ({ signOut: vi.fn(), status: 'authenticated' }),
}));

const ITEM = {
  id: 'i1',
  code: 'PW-1',
  name_bn: 'ফিস প্লেট',
  name_en: 'Fish plate',
  uom: 'NOS',
  ft_in: false,
  group: 'FIT',
  level: 'LOW',
  qty: null,
};
const ROW = {
  id: 'r1',
  number: 'REQ/0001',
  state: 'COMPLETED',
  handing: 'READY',
  office: 'SSAE/WAY-CML',
  via: 'APP',
  gang: '74',
  lines: 1,
  items_bn: ['ফিস প্লেট'],
  items_en: ['Fish plate'],
  requester_bn: 'আব্দুল করিম',
  requester_en: 'Abdul Karim',
  submitted_at: '2026-12-25T03:00:00Z',
  created_at: '2026-12-25T03:00:00Z',
};
const LINE = {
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
  ft_in: false,
  free: 12,
  short: true,
  entitlement: [],
};
function status(key: string, state: string, more: object = {}) {
  return { key, state, result: '', at: null, by_bn: '', by_en: '', reason: '', ...more };
}
const DOC = {
  ...ROW,
  state: 'PENDING_APPROVAL',
  handing: '',
  lines: [LINE],
  issues: [],
  returns: [],
  return_requests: [],
  office_phone: '01700-000000',
  work: {
    work_type_bn: 'রুটিন',
    work_type_en: 'Routine',
    line_side: ['Up'],
    km_from: 299.4,
    km_to: 299.6,
    description: 'Fix',
  },
  collector: null,
  purpose: '',
  decision_comment: '',
  split: [],
  status: [
    status('sent', 'done', { at: '2026-12-25T03:00:00Z', by_en: 'Abdul Karim' }),
    status('incharge', 'now'),
    status('ready', 'next'),
    status('issued', 'next'),
  ],
};

function phone(path: string, type: string, permissions: string[], more: object = {}) {
  // the writer follows it; the store answers it
  const doc = { ...DOC, can_approve: type !== 'MOBILE', is_writer: type === 'MOBILE', ...more };
  const seen: { url: string; body: unknown }[] = [];
  const keep = async (request: Request) => {
    seen.push({
      url: new URL(request.url).pathname,
      body: await request.json().catch(() => null),
    });
  };
  const patch = http.patch('*/api/v1/br/requisitions/r1/', async ({ request }) => {
    await keep(request);
    return HttpResponse.json({ ...doc, state: 'PENDING_APPROVAL' });
  });
  const none = { count: 0, next: null, previous: null, results: [] };
  server.use(
    patch,
    http.get('*/api/v1/me/', () =>
      HttpResponse.json(meFixture({ permissions: permissions.map((p) => perm(p)) })),
    ),
    http.get('*/api/v1/br/me/scope/', () =>
      HttpResponse.json({
        dashboard_type: type,
        dashboard_types: [type],
        roles: [],
        title: { name_bn: 'রোল', name_en: 'AEN Cumilla' },
        person: { name_bn: 'আব্দুল করিম', name_en: 'Abdul Karim' },
        offices: [
          { key: 'SSAE/WAY-CML', display_code: 'CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' },
        ],
      }),
    ),
    http.get('*/api/v1/br/notify/inbox/unread-count/', () => HttpResponse.json({ unread: 2 })),
    http.get('*/api/v1/br/approvals/inbox/', () =>
      HttpResponse.json({ ...none, counts: { requisition: 1 } }),
    ),
    http.get('*/api/v1/br/return-requests/', () => HttpResponse.json(none)),
    http.get('*/api/v1/br/m/home/', () =>
      HttpResponse.json({
        person: {
          name_bn: 'আব্দুল করিম',
          name_en: 'Abdul Karim',
          designation_bn: 'মেট',
          designation_en: 'Mate',
        },
        office: { key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla', phone: '' },
        gang: null,
        ready: [ROW],
        active: 3,
      }),
    ),
    http.get('*/api/v1/br/m/items/', () =>
      HttpResponse.json({ results: [ITEM], more: false, page: 1 }),
    ),
    http.get('*/api/v1/br/m/form/', () =>
      HttpResponse.json({
        office: 'SSAE/WAY-CML',
        gang: 'g1',
        me: 'e1',
        work_types: [{ id: 'w1', name_bn: 'রুটিন', name_en: 'Routine' }],
        line_sides: ['Up', 'Down', 'Yard'],
        collectors: [
          {
            id: 'e1',
            name_bn: 'আব্দুল করিম',
            name_en: 'Abdul Karim',
            designation_bn: 'মেট',
            designation_en: 'Mate',
            reachable: true,
          },
        ],
        groups: [],
      }),
    ),
    http.get('*/api/v1/br/requisitions/r1/', () => HttpResponse.json(doc)),
    http.post('*/api/v1/br/limits/check/', async ({ request }) => {
      const said = (await request.json()) as { person: string; lines: { qty: string }[] };
      return HttpResponse.json(
        said.lines.map((l) => ({
          item: 'i1',
          asked: l.qty,
          used: '4',
          left: '1',
          over: Number(l.qty) > 1,
          why: Number(l.qty) > 1 ? ['month'] : [],
          rule: {
            by: 'post',
            post: 'MATE',
            of: 'item',
            every_store: true,
            per_issue: null,
            per_month: '5',
          },
        })),
      );
    }),
    http.post('*/api/v1/br/requisitions/', async ({ request }) => {
      await keep(request);
      return HttpResponse.json(doc, { status: 201 });
    }),
    http.post('*/api/v1/br/requisitions/r1/:step/', async ({ request }) => {
      await keep(request);
      return HttpResponse.json(doc);
    }),
  );
  renderPages(path, <Shell />);
  return seen;
}

beforeEach(async () => {
  sessionStorage.clear();
  await act(async () => {
    await i18n.changeLanguage('en');
  });
});

/** As BrShell does it: one shell for the phone paths, the desktop pages for the rest. */
function Shell() {
  return isPhonePath(useLocation().pathname) ? <MobileShell /> : <Outlet />;
}

const REQ = ['workflow.requisition.create'];

test('a requester lands on the phone home, with what is ready first', async () => {
  phone('/', 'MOBILE', REQ);
  expect(await screen.findByText('Your items are ready')).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: 'Abdul Karim' })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: '2 new alerts' })).toHaveAttribute('href', '/m/alerts');
  expect(screen.getByText('3 active')).toBeInTheDocument();
});

test('a request is picked, described with chips and sent for approval', async () => {
  const user = userEvent.setup();
  const seen = phone('/m/new', 'MOBILE', REQ);
  expect(await screen.findByText(/Low stock/)).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Add Fish plate' }));
  await user.click(screen.getByRole('button', { name: 'More Fish plate' }));
  expect(await screen.findByTestId('limit')).toHaveTextContent(
    'Limit of the post: 5 per month · drawn this month 4 · can be issued now 1',
  );
  await user.click(screen.getByRole('button', { name: /Items chosen: 1/ }));
  await user.click(await screen.findByRole('button', { name: 'Routine' }));
  expect(await screen.findByText(/Above your limit/)).toBeInTheDocument(); // it is sent all the same
  await user.click(screen.getByRole('button', { name: 'Up' }));
  await user.type(screen.getByLabelText('Km from'), '299/4');
  await user.click(screen.getByRole('button', { name: 'Send request' }));
  expect(await screen.findByText('Request sent')).toBeInTheDocument(); // the tracking page
  expect(seen.map((x) => x.url)).toEqual(['/api/v1/br/requisitions/']); // written and sent in one step
  expect(seen[0]?.body).toMatchObject({
    via: 'APP',
    gang: 'g1',
    collector: 'e1',
    lines: [{ item: 'i1', qty: '2' }],
    send: true,
    client_key: expect.any(String) as string,
    work: { work_type: 'w1', line_side: ['Up'], km_from: '299.400', description: 'রুটিন' },
  });
});

test('the store approves less than was asked', async () => {
  const user = userEvent.setup();
  server.use(
    http.get('*/api/v1/br/approvals/a1/', () =>
      HttpResponse.json({
        id: 'a1',
        type: 'requisition',
        document_id: 'r1',
        facts: [],
        lines: [],
        papers: [],
      }),
    ),
  );
  const seen = phone('/m/approve/a1', 'INCHARGE', REQ);
  const box = await screen.findByRole('textbox', { name: 'Fish plate' });
  expect(screen.getByRole('button', { name: 'Reject' })).toBeDisabled(); // needs a reason
  await user.clear(box);
  await user.type(box, '১২');
  await user.click(screen.getByRole('button', { name: 'Approve' }));
  await waitFor(() => expect(seen).toHaveLength(1));
  expect(seen[0]).toEqual({
    url: '/api/v1/br/requisitions/r1/approve/',
    body: { quantities: { 1: '12' }, comment: '' },
  });
});

test('an approver sees what the one before agreed to, and cuts a line to the limit', async () => {
  const user = userEvent.setup();
  const answer = {
    id: 'a1',
    type: 'requisition',
    document_id: 'r1',
    facts: [],
    lines: [],
    papers: [],
  };
  server.use(http.get('*/api/v1/br/approvals/a1/', () => HttpResponse.json(answer)));
  const limit = {
    item: 'i1',
    asked: '15',
    used: '0',
    left: '5',
    over: true,
    why: ['issue'],
    rule: {
      by: 'post',
      post: 'MATE',
      of: 'item',
      every_store: false,
      per_issue: '5',
      per_month: null,
    },
  };
  phone('/m/approve/a1', 'INCHARGE', REQ, { lines: [{ ...LINE, approved: 15, limit }] });
  expect(await screen.findByRole('textbox', { name: 'Fish plate' })).toHaveValue('15');
  await user.click(screen.getByRole('button', { name: 'Cut to 5' }));
  expect(screen.getByRole('textbox', { name: 'Fish plate' })).toHaveValue('5');
});

test('the store and the officer get their own home and menu', async () => {
  phone('/m', 'INCHARGE', [...REQ, 'br.store.issue']);
  expect(await screen.findByRole('link', { name: 'Quick stock out' })).toBeInTheDocument();
  const menu = screen.getByRole('navigation', { name: 'Bottom menu' });
  expect(within(menu).getByRole('link', { name: /Approvals/ })).toBeInTheDocument();
  expect(within(menu).queryByRole('link', { name: 'Requests' })).not.toBeInTheDocument();
});

test('a page the person has no right to is refused', async () => {
  phone('/m/out', 'MOBILE', REQ);
  await screen.findByRole('navigation', { name: 'Bottom menu' });
  await waitFor(() => expect(screen.queryByText('Quick stock out')).not.toBeInTheDocument());
  expect(screen.queryByText(/Step 1/)).not.toBeInTheDocument();
});

test('links of messages open the phone page when there is one', () => {
  expect(phoneLink('/br/approvals?id=x')).toBe('/m/approve/x');
  expect(phoneLink('/br/requisitions')).toBe('/m/requests');
  expect(phoneLink('/br/requisitions?id=r1')).toBe('/m/requests/r1');
  expect(phoneLink('/br/monthly')).toBe('/br/monthly');
  expect(phoneLink('//evil.test')).toBe('');
  expect(statusOf({ state: 'COMPLETED', handing: 'COLLECTED' }).key).toBe('collected');
  expect(statusOf({ state: 'PARTIALLY_ISSUED', handing: 'READY' }).key).toBe('ready');
});

test('a request that was sent back says why, and is corrected and sent again', async () => {
  const user = userEvent.setup();
  const seen = phone('/m/requests/r1', 'MOBILE', REQ, {
    state: 'DRAFT',
    decision_comment: 'Wrong kilometre',
    collector: { id: 'e1' },
    work: { ...DOC.work, work_type: 'w1' },
  });
  expect(await screen.findByText('Wrong kilometre')).toBeInTheDocument();
  await user.click(screen.getByRole('link', { name: 'Correct and send again' }));
  const mine = await screen.findByRole('list', { name: 'Items of the request' });
  await user.click(within(mine).getByRole('button', { name: 'Less Fish plate' })); // 20 to 19
  await user.click(screen.getByRole('button', { name: /Items chosen: 1/ }));
  expect(await screen.findByLabelText('Km from')).toHaveValue('299/4');
  await user.click(screen.getByRole('button', { name: 'Send request' }));
  await waitFor(() => expect(seen).toHaveLength(1));
  expect(seen[0]).toMatchObject({
    url: '/api/v1/br/requisitions/r1/',
    body: { send: true, collector: 'e1', lines: [{ item: 'i1', qty: '19' }] },
  });
});

test('who only follows a request cannot withdraw it', async () => {
  phone('/m/requests/r1', 'MOBILE', REQ, { is_writer: false });
  await screen.findByText('Request sent');
  expect(screen.queryByRole('button', { name: /Cancel/ })).not.toBeInTheDocument();
});

test('a part that was issued is not the end of the request', async () => {
  phone('/m/requests/r1', 'MOBILE', REQ, {
    state: 'PARTIALLY_ISSUED',
    handing: 'COLLECTED',
    issues: [{ id: 'x', challan_no: 'CH-1', reversed: false }],
    status: [
      status('sent', 'done'),
      status('incharge', 'done', { result: 'approved', by_en: 'Kamal', reason: 'Less for now' }),
      status('ready', 'now'),
      status('issued', 'part', { challan_no: 'CH-1' }),
    ],
    split: [{ id: 'r2', number: 'REQ/0002', state: 'PENDING_APPROVAL' }],
  });
  expect(await screen.findByText('A part was issued, the rest follows')).toBeInTheDocument();
  expect(screen.getByText('The store is preparing the items')).toBeInTheDocument();
  expect(screen.getByText('Kamal · Less for now')).toBeInTheDocument();
  expect(screen.getByText('CH-1')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'The other items are in REQ/0002' })).toHaveAttribute(
    'href',
    '/m/requests/r2',
  );
});

test('sending again after a lost answer keeps the key, so nothing is doubled', async () => {
  const user = userEvent.setup();
  phone('/m/new', 'MOBILE', REQ);
  const keys: string[] = [];
  server.use(
    http.post('*/api/v1/br/requisitions/', async ({ request }) => {
      keys.push(((await request.json()) as { client_key: string }).client_key);
      return HttpResponse.error();
    }),
  );
  await user.click(await screen.findByRole('button', { name: 'Add Fish plate' }));
  await user.click(screen.getByRole('button', { name: /Items chosen: 1/ }));
  await user.click(await screen.findByRole('button', { name: 'Routine' }));
  const press = () => user.click(screen.getByRole('button', { name: 'Send request' }));
  await press();
  await waitFor(() => expect(keys).toHaveLength(1));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Send request' })).toBeEnabled());
  await press();
  await waitFor(() => expect(keys).toHaveLength(2));
  expect(keys[1]).toBe(keys[0]);
  // something else is another request
  await waitFor(() => expect(screen.getByRole('button', { name: 'Send request' })).toBeEnabled());
  await user.click(screen.getByRole('button', { name: 'Up' }));
  await press();
  await waitFor(() => expect(keys).toHaveLength(3));
  expect(keys[2]).not.toBe(keys[0]);
});

test.each([
  ['DRAFT', /sent this request back/],
  ['CANCELLED', /was cancelled/],
])('a repeated press on a request that is %s now does not say it was sent', async (state, says) => {
  const user = userEvent.setup();
  phone('/m/new', 'MOBILE', REQ);
  server.use(http.post('*/api/v1/br/requisitions/', () => HttpResponse.json({ id: 'r1', state })));
  await user.click(await screen.findByRole('button', { name: 'Add Fish plate' }));
  await user.click(screen.getByRole('button', { name: /Items chosen: 1/ }));
  await user.click(await screen.findByRole('button', { name: 'Routine' }));
  await user.click(screen.getByRole('button', { name: 'Send request' }));
  expect(await screen.findByText(says)).toBeInTheDocument();
  expect(screen.queryByText('The request was sent.')).not.toBeInTheDocument();
});

test('the key of a lost send outlives leaving the page', async () => {
  const user = userEvent.setup();
  const keys: string[] = [];
  for (let round = 1; round <= 2; round += 1) {
    phone('/m/new', 'MOBILE', REQ);
    server.use(
      http.post('*/api/v1/br/requisitions/', async ({ request }) => {
        keys.push(((await request.json()) as { client_key: string }).client_key);
        return HttpResponse.error();
      }),
    );
    await user.click(await screen.findByRole('button', { name: 'Add Fish plate' }));
    await user.click(screen.getByRole('button', { name: /Items chosen: 1/ }));
    await user.click(await screen.findByRole('button', { name: 'Routine' }));
    await user.click(screen.getByRole('button', { name: 'Send request' }));
    await waitFor(() => expect(keys).toHaveLength(round));
    cleanup();
  }
  expect(keys[1]).toBe(keys[0]);
});

test('typing 0 on the way to 0.5 does not take the item away', async () => {
  const user = userEvent.setup();
  phone('/m/new', 'MOBILE', REQ);
  await user.click(await screen.findByRole('button', { name: 'Add Fish plate' }));
  const box = screen.getByRole('textbox', { name: 'Fish plate' });
  await user.clear(box);
  await user.type(box, '0.5');
  expect(screen.getByRole('textbox', { name: 'Fish plate' })).toHaveValue('0.5');
  await user.click(screen.getByRole('button', { name: 'Less Fish plate' }));
  expect(await screen.findByRole('button', { name: 'Add Fish plate' })).toBeInTheDocument();
});

test('without an answer on who this is, no home of somebody else is shown', async () => {
  const user = userEvent.setup();
  phone('/m', 'MOBILE', REQ);
  let broken = true;
  server.use(
    http.get('*/api/v1/br/me/scope/', () =>
      broken ? HttpResponse.json({}, { status: 500 }) : undefined,
    ),
  );
  const again = await screen.findByRole('button', { name: 'Try again' }, { timeout: 15000 });
  expect(screen.queryByRole('link', { name: /Approvals/ })).not.toBeInTheDocument();
  broken = false;
  await user.click(again);
  expect(await screen.findByText('Your items are ready')).toBeInTheDocument();
}, 25000);

test('a message about a request that waits for the officer opens the answer page', async () => {
  server.use(
    http.get('*/api/v1/br/approvals/r1/', () =>
      HttpResponse.json({
        id: 'a1',
        type: 'requisition',
        document_id: 'r1',
        facts: [],
        lines: [],
        papers: [],
      }),
    ),
  );
  phone('/m/requests/r1', 'INCHARGE', ['workflow.requisition.approve']);
  expect(await screen.findByRole('button', { name: 'Approve' })).toBeInTheDocument();
});

test('a paper shows from which stock to which', async () => {
  server.use(
    http.get('*/api/v1/br/approvals/a2/', () =>
      HttpResponse.json({
        id: 'a2',
        type: 'stock_transfer',
        type_name_bn: 'স্থানান্তর',
        type_name_en: 'Change of category',
        number: 'M-1',
        document_id: 'd2',
        requester: 'Keeper',
        facts: [],
        papers: [],
        lines: [
          {
            item_code: 'PW-1',
            item_name_bn: 'ফিস প্লেট',
            item_name_en: 'Fish plate',
            qty: 3,
            uom: 'NOS',
            pool: 'IMP',
            grade: 'NEW',
            to_grade: 'US',
            note: '',
            system_qty: 9,
            counted_qty: 6,
          },
        ],
      }),
    ),
  );
  phone('/m/approve/a2', 'INCHARGE', ['workflow.requisition.approve']);
  const row = (await screen.findByText('Fish plate')).closest('li');
  expect(row).toHaveTextContent(/New.*→.*U\/S/);
  expect(row).toHaveTextContent(/In the books 9.*Counted 6/);
});

test('unused items are asked back from the phone', async () => {
  const user = userEvent.setup();
  const seen = phone('/m/return', 'MOBILE', REQ);
  server.use(
    http.get('*/api/v1/br/m/returnable/', () =>
      HttpResponse.json({
        results: [
          {
            requisition: 'r1',
            number: 'REQ/0001',
            line_no: 1,
            item_name_bn: 'ফিস প্লেট',
            item_name_en: 'Fish plate',
            uom: 'NOS',
            ft_in: false,
            issued: 5,
            can_return: 5,
          },
        ],
      }),
    ),
  );
  await user.click(await screen.findByRole('button', { name: 'Return Fish plate' }));
  await user.click(screen.getByRole('button', { name: 'Tell the store' }));
  await waitFor(() => expect(seen).toHaveLength(1));
  expect(seen[0]).toMatchObject({
    url: '/api/v1/br/requisitions/r1/return-request/',
    body: { line_no: 1, qty: '1', client_key: expect.any(String) as string },
  });
});

test('the store takes returned items in, or says why not', async () => {
  const user = userEvent.setup();
  phone('/m', 'INCHARGE', [...REQ, 'br.store.receive']);
  const sent: unknown[] = [];
  server.use(
    http.get('*/api/v1/br/return-requests/', () =>
      HttpResponse.json({
        count: 1,
        next: null,
        previous: null,
        results: [
          {
            id: 'b1',
            number: 'REQ/0001',
            line_no: 1,
            item_name_bn: 'ফিস প্লেট',
            item_name_en: 'Fish plate',
            uom: 'NOS',
            qty: '5',
            reason: 'left over',
            state: 'WAITING',
          },
        ],
      }),
    ),
    http.post('*/api/v1/br/return-requests/b1/accept/', async ({ request }) => {
      sent.push(await request.json());
      return HttpResponse.json({});
    }),
  );
  await user.click(await screen.findByRole('button', { name: /Open Fish plate/ }));
  expect(screen.getByRole('button', { name: 'Take into stock' })).toBeDisabled(); // needs a condition
  expect(screen.getByRole('button', { name: 'Do not take' })).toBeDisabled(); // needs a reason
  await user.click(screen.getByRole('button', { name: 'S/H' }));
  await user.click(screen.getByRole('button', { name: 'Take into stock' }));
  await waitFor(() => expect(sent).toEqual([{ grade: 'SH' }]));
});

test('a tap on a message marks it read at once and opens its request', async () => {
  const user = userEvent.setup();
  phone('/m/alerts', 'MOBILE', REQ);
  server.use(
    http.get('*/api/v1/br/notify/inbox/', () =>
      HttpResponse.json({
        count: 1,
        results: [
          {
            id: 'n1',
            event_code: 'br.req.ready',
            subject: 'Your items are ready',
            body: 'REQ/0001',
            link: '/br/requisitions?id=r1',
            office_key: null,
            read_at: null,
            created_at: '2026-12-25T03:00:00Z',
          },
        ],
      }),
    ),
    http.post('*/api/v1/br/notify/inbox/n1/read/', () => HttpResponse.json({}, { status: 500 })),
  );
  await user.click(await screen.findByRole('button', { name: /Your items are ready/ }));
  expect(await screen.findByText('Request sent')).toBeInTheDocument(); // even when marking failed
});

test('a code that could not be sent does not hold the stock twice', async () => {
  const user = userEvent.setup();
  phone('/m/out', 'INCHARGE', [...REQ, 'br.store.issue']);
  const calls: string[] = [];
  let sms = false;
  const doc = { id: 'o1', stage: 'READY', office: 'SSAE/WAY-CML', challan_no: '', children: [] };
  const person = {
    id: 'e1',
    name_bn: 'আব্দুল করিম',
    name_en: 'Abdul Karim',
    mobile: '',
    designation_bn: 'মেট',
    designation_en: 'Mate',
  };
  server.use(
    http.get('*/api/v1/br/direct-out/', () => HttpResponse.json({ count: 0, results: [] })),
    http.get('*/api/v1/br/direct-out/stores/', () =>
      HttpResponse.json([{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }]),
    ),
    http.get('*/api/v1/br/direct-out/lookup/', () =>
      HttpResponse.json({
        gangs: [],
        employees: [person],
        work_types: [{ id: 'w1', code: 'R', name_bn: 'রুটিন', name_en: 'Routine' }],
        approval: 'above_limit',
        in_charge: false,
        otp_required: true,
      }),
    ),
    http.get('*/api/v1/br/direct-out/stock/', () =>
      HttpResponse.json([{ ...ITEM, stock: [{ pool: 'IMP', grade: 'NEW', available: '9' }] }]),
    ),
    http.post('*/api/v1/br/direct-out/', () => {
      calls.push('make');
      return HttpResponse.json(doc, { status: 201 });
    }),
    http.post('*/api/v1/br/direct-out/o1/:step/', ({ params }) => {
      calls.push(String(params.step));
      if (params.step !== 'otp') return HttpResponse.json(doc);
      return sms
        ? HttpResponse.json({
            otp_required: true,
            challenges: { incharge: { challenge_id: 'c', channel: 'sms', masked_target: '***' } },
          })
        : HttpResponse.json({}, { status: 503 });
    }),
  );
  await user.selectOptions(await screen.findByLabelText('Receiver'), 'e1');
  await user.click(screen.getByRole('button', { name: 'Routine' }));
  await user.click(screen.getByRole('button', { name: 'Next' }));
  await user.type(screen.getByRole('searchbox'), 'fish');
  await user.click(await screen.findByRole('button', { name: /Fish plate/ }));
  const press = () => user.click(screen.getByRole('button', { name: 'Send code and issue' }));
  await press();
  await waitFor(() => expect(calls).toEqual(['make', 'submit', 'otp']));
  sms = true;
  await waitFor(() =>
    expect(screen.getByRole('button', { name: 'Send code and issue' })).toBeEnabled(),
  );
  await press();
  expect(await screen.findByRole('dialog')).toBeInTheDocument();
  expect(calls).toEqual(['make', 'submit', 'otp', 'otp']);
});

test('an officer sees the stores, the months and the returns; numbers only once they are known', async () => {
  phone('/m', 'AEN', ['workflow.requisition.approve']);
  server.use(
    http.get('*/api/v1/br/dashboard/AEN/', () =>
      HttpResponse.json({
        type: 'AEN',
        day: '2026-12-25',
        offices: [{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }],
        kpis: [{ key: 'below_reorder', value: 47 }],
        trend: [{ month: '2026-12', receipts: 5, issues: 3, value: 1 }],
        returns: { month: '2026-11', submitted: 1, of: 2, late: 0, link: '/br/monthly' },
        stores: [],
      }),
    ),
  );
  expect(await screen.findByText('47')).toBeInTheDocument();
  expect(screen.getByText(/1 of 2/)).toBeInTheDocument();
  expect(document.querySelector('.br-dash-card')).toBeInTheDocument();
});
