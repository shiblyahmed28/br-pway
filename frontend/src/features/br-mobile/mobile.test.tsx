import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { Route, Routes, useLocation } from 'react-router';
import i18n from '@/i18n';
import { BrOutlet } from '@/layouts/br/BrOutlet';
import { isPhonePath, MobileShell } from '@/layouts/br/MobileShell';
import { meFixture, perm } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { phoneLink, statusOf } from './words';

vi.mock('@/auth/AuthProvider', () => ({
  useAuth: () => ({ signOut: vi.fn(), user: null, status: 'authenticated' }),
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
  free: 12,
  short: true,
  entitlement: [],
};
const DOC = {
  ...ROW,
  state: 'PENDING_APPROVAL',
  handing: '',
  lines: [LINE],
  issues: [],
  returns: [],
  return_requests: [],
  can_approve: true,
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
  timeline: [{ at: '2026-12-25T03:00:00Z', action: 'submitted' }],
};

function phone(path: string, type: string, permissions: string[]) {
  const seen: { url: string; body: unknown }[] = [];
  const keep = async (request: Request) => {
    seen.push({
      url: new URL(request.url).pathname,
      body: await request.json().catch(() => null),
    });
  };
  const none = { count: 0, next: null, previous: null, results: [] };
  server.use(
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
        returnable: 1,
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
    http.get('*/api/v1/br/requisitions/r1/', () => HttpResponse.json(DOC)),
    http.post('*/api/v1/br/requisitions/', async ({ request }) => {
      await keep(request);
      return HttpResponse.json(DOC, { status: 201 });
    }),
    http.post('*/api/v1/br/requisitions/r1/:step/', async ({ request }) => {
      await keep(request);
      return HttpResponse.json(DOC);
    }),
  );
  renderApp(
    <Routes>
      <Route element={<Shell />}>
        <Route path="*" element={null} />
      </Route>
    </Routes>,
    path,
  );
  return seen;
}

beforeEach(async () => {
  await act(async () => {
    await i18n.changeLanguage('en');
  });
});

/** As BrShell does it: one shell for the phone paths, the desktop pages for the rest. */
function Shell() {
  return isPhonePath(useLocation().pathname) ? <MobileShell /> : <BrOutlet />;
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
  await user.click(screen.getByRole('button', { name: /Items chosen: 1/ }));
  await user.click(await screen.findByRole('button', { name: 'Routine' }));
  await user.click(screen.getByRole('button', { name: 'Up' }));
  await user.type(screen.getByLabelText('Km from'), '299/4');
  await user.click(screen.getByRole('button', { name: 'Send request' }));
  expect(await screen.findByText('Request sent')).toBeInTheDocument(); // the tracking page
  expect(seen.map((x) => x.url)).toEqual([
    '/api/v1/br/requisitions/',
    '/api/v1/br/requisitions/r1/submit/',
  ]);
  expect(seen[0]?.body).toMatchObject({
    via: 'APP',
    gang: 'g1',
    collector: 'e1',
    lines: [{ item: 'i1', qty: '2' }],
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
  expect(phoneLink('/br/monthly')).toBe('/br/monthly');
  expect(phoneLink('//evil.test')).toBe('');
  expect(statusOf({ state: 'COMPLETED', handing: 'COLLECTED' }).key).toBe('collected');
  expect(statusOf({ state: 'PARTIALLY_ISSUED', handing: 'READY' }).key).toBe('ready');
});
