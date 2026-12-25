import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import type { EmployeeRow, OfficeNode, OfficeRole } from '@/api/brOrg';
import { UsersPage } from './UsersPage';

const node = (key: string, rank: number, children: OfficeNode[] = [], store = false): OfficeNode =>
  ({
    key,
    display_code: key,
    level: `L${rank}`,
    level_rank: rank,
    level_name_bn: 'স্তর',
    level_name_en: 'Level',
    band_color: '#EEEEEE',
    node_color: '#BBBBBB',
    parent: null,
    name_bn: `${key} bn`,
    name_en: `${key} en`,
    status: 'ACTIVE',
    station_code: null,
    lat: null,
    lon: null,
    address: '',
    phone: '',
    email: '',
    sort: 0,
    has_store: store,
    roles_count: 0,
    holders_count: 0,
    children,
  }) as OfficeNode;

const TREE = [node('SUBDIV-CML', 4, [node('S-CML', 5, [], true), node('S-LKM', 5, [], true)])];

const emp = (over: Partial<EmployeeRow>): EmployeeRow => ({
  id: 'e1',
  employee_no: null,
  name_bn: 'শাহানা পারভীন',
  name_en: 'Shahana Parvin',
  designation: 'OPERATOR',
  designation_name_bn: 'কম্পিউটার অপারেটর',
  designation_name_en: 'Computer Operator',
  office: 'S-CML',
  gang: null,
  staff_type: 'OPERATOR',
  mobile: '+8801819000456',
  email: null,
  has_login: true,
  is_active: true,
  username: 'sk.cml',
  user_id: 'u1',
  login_active: true,
  photo_id: null,
  signature_id: null,
  roles: [{ code: 'SK-CML', role_type: 'END_USER', office: 'S-CML' }],
  ...over,
});

const role = (over: Partial<OfficeRole> = {}): OfficeRole => ({
  code: 'AEN-CML',
  name_bn: 'এইএন',
  name_en: 'AEN',
  is_active: true,
  office: 'SUBDIV-CML',
  post: 'AEN',
  role_type: 'MONITORING',
  dashboard_type: 'SUBDIV',
  scope_mode: 'SUBTREE',
  auto_include: true,
  own_records_only: false,
  map_view: true,
  map_edit: false,
  permissions: ['inventory.stock.view'],
  extra_offices: [],
  excluded_offices: [],
  reaches_stores: 2,
  holders: [],
  ...over,
});

const PERMS = [
  {
    code: 'inventory.stock.force_close',
    module: 'inventory',
    name_en: 'Close stock by force',
    name_bn: 'জোর করে বন্ধ',
    is_sensitive: false,
  },
  {
    code: 'inventory.stock.view',
    module: 'inventory',
    name_en: 'Stock',
    name_bn: 'মজুদ',
    is_sensitive: false,
  },
  {
    code: 'inventory.stock.create',
    module: 'inventory',
    name_en: 'Stock',
    name_bn: 'মজুদ',
    is_sensitive: false,
  },
];

function setup(
  permissions: string[],
  rows: EmployeeRow[] = [
    emp({}),
    emp({ id: 'e2', name_en: 'Locked Person', name_bn: 'লক', login_active: false, roles: [] }),
    emp({
      id: 'e3',
      name_en: 'No Login',
      name_bn: 'নেই',
      has_login: false,
      user_id: null,
      login_active: null,
      roles: [],
    }),
  ],
) {
  const calls: { employees: string[]; patch: unknown[] } = { employees: [], patch: [] };
  server.use(
    http.get('*/api/v1/me/', () =>
      HttpResponse.json({
        id: '1',
        username: 'x',
        email: 'x@x.test',
        display_name: 'X',
        is_active: true,
        is_super_admin: false,
        last_login_at: null,
        profile: { designation: '', phone: '', photo_path: '', org_unit: null },
        preferences: { language: 'en' },
        organizations: [],
        permissions: permissions.map((code) => ({
          code,
          everything: true,
          warehouse_ids: [],
          org_unit_ids: [],
        })),
        permissions_organization: null,
      }),
    ),
    http.get('*/api/v1/br/offices/tree/', () => HttpResponse.json(TREE)),
    http.get('*/api/v1/br/employees/', ({ request }) => {
      calls.employees.push(new URL(request.url).search);
      return HttpResponse.json({ count: rows.length, results: rows });
    }),
    http.get('*/api/v1/br/offices/SUBDIV-CML/roles/', () => HttpResponse.json([role()])),
    http.patch('*/api/v1/br/offices/SUBDIV-CML/roles/AEN-CML/', async ({ request }) => {
      calls.patch.push(await request.json());
      return HttpResponse.json(role());
    }),
    http.get('*/api/v1/permissions/', () => HttpResponse.json(PERMS)),
  );
  renderApp(<UsersPage />);
  return calls;
}

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

// jsdom cannot send a multipart body through MSW, so those POSTs alone are answered at fetch
function answerUploads(): string[] {
  const sent: string[] = [];
  const real = window.fetch.bind(window);
  vi.spyOn(window, 'fetch').mockImplementation((input, init) => {
    if (!(init?.body instanceof FormData)) return real(input, init);
    sent.push(`${String(input).split('/br/')[1]} ${(init.body.get('file') as File).name}`);
    return Promise.resolve(Response.json({ id: 'x' }));
  });
  return sent;
}

afterEach(() => vi.restoreAllMocks());

describe('UsersPage', () => {
  it('lists people with role chips and Active / Locked / No login status', async () => {
    setup(['br.hrm.manage']);
    expect(await screen.findByText('Shahana Parvin')).toBeInTheDocument();
    expect(screen.getByText('SK-CML')).toBeInTheDocument();
    expect(screen.getByText('Active')).toBeInTheDocument();
    expect(screen.getByText('Locked')).toBeInTheDocument();
    expect(screen.getByText('No login')).toBeInTheDocument();
    expect(screen.getByText('Users (3)')).toBeInTheDocument();
  });

  it('sends the search and role-type filters to the server', async () => {
    const calls = setup(['br.hrm.manage']);
    const user = userEvent.setup();
    await screen.findByText('Shahana Parvin');
    await user.type(screen.getByPlaceholderText('Search by name, mobile or ID'), 'shahana{Enter}');
    await waitFor(() => expect(calls.employees.some((q) => q.includes('q=shahana'))).toBe(true));
    await user.click(screen.getByLabelText('Role type'));
    await user.click(
      await screen.findByText('Monitoring', { selector: '.ant-select-item-option-content' }),
    );
    await waitFor(() =>
      expect(calls.employees.some((q) => q.includes('role_type=MONITORING'))).toBe(true),
    );
  });

  it('shows the Roles tab and the reset/lock actions only to people who may manage them', async () => {
    setup(['br.hrm.manage_own']);
    await screen.findByText('Shahana Parvin');
    expect(screen.queryByRole('tab', { name: 'Roles' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Send link again' })).toBeNull();
  });

  it('manage users can send the link again', async () => {
    setup(['br.hrm.manage']);
    await screen.findByText('Shahana Parvin');
    expect(screen.getAllByRole('button', { name: 'Send link again' })).toHaveLength(1);
    expect(screen.getAllByRole('button', { name: 'Lock login' })).toHaveLength(1);
  });

  it('manage users can open code entry again for a person locked out by wrong codes', async () => {
    const unlocked: string[] = [];
    server.use(
      http.post('*/api/v1/br/users/:id/unlock-otp/', ({ params }) => {
        unlocked.push(String(params.id));
        return HttpResponse.json({ unlocked: true });
      }),
    );
    setup(['br.hrm.manage']);
    await screen.findByText('Shahana Parvin');
    await userEvent.click(screen.getByRole('button', { name: 'Unlock code entry' }));
    await waitFor(() => expect(unlocked).toHaveLength(1));
  });

  it('manage users can add a signature and remove a photo of a person without a login', async () => {
    const calls = setup(
      ['br.hrm.manage'],
      [emp({ has_login: false, user_id: null, photo_id: 'p1' })],
    );
    const done = answerUploads();
    server.use(
      http.get('*/api/v1/attachments/p1/download-url/', () =>
        HttpResponse.json({ url: '/x.png', expires_in: 60 }),
      ),
      http.delete('*/api/v1/br/employees/e1/photo/', () => {
        done.push('clear');
        return HttpResponse.json(emp({}));
      }),
    );
    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: 'Photo & signature' }));
    expect(await screen.findByRole('img', { name: 'Photo' })).toHaveAttribute('src', '/x.png');
    const inputs = document.querySelectorAll<HTMLInputElement>('input[type=file]');
    await user.upload(inputs[1]!, new File(['x'], 's.png', { type: 'image/png' }));
    await waitFor(() => expect(done).toEqual(['employees/e1/signature/ s.png']));
    await user.click(screen.getByRole('button', { name: 'Remove' }));
    await user.click(await screen.findByRole('button', { name: 'OK' }));
    await waitFor(() => expect(done).toContain('clear'));
    expect(calls.employees.length).toBeGreaterThan(1); // the list is read again
  });

  it('the role editor saves the changed scope as extras and excludes', async () => {
    const calls = setup(['br.hrm.manage', 'br.roles.manage', 'rbac.role.view']);
    const user = userEvent.setup();
    await screen.findByText('Shahana Parvin');
    await user.click(screen.getByRole('tab', { name: 'Roles' }));
    await user.click(screen.getAllByLabelText('Office').at(-1)!);
    await user.click(
      await screen.findByText(/^SUBDIV-CML en \(SUBDIV-CML\)/, {
        selector: '.ant-select-item-option-content',
      }),
    );
    await user.click(await screen.findByRole('button', { name: 'Edit' }));
    const drawer = await screen.findByRole('dialog');
    // default for SUBTREE: both stores ticked; untick S-LKM
    const tree = within(drawer).getByRole('tree');
    const lkm = within(tree).getByText('S-LKM en (S-LKM)');
    await user.click(lkm);
    expect(await within(drawer).findByTestId('scope-diff')).toHaveTextContent(
      'Added: 0 · Removed: 1',
    );
    // every permission is said by its name, never by a code
    expect(within(drawer).getByText('Close stock by force')).toBeInTheDocument();
    expect(within(drawer).getByText('Stock (general)')).toBeInTheDocument();
    await user.click(within(drawer).getByLabelText('inventory.stock.create'));
    await user.click(within(drawer).getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(calls.patch).toHaveLength(1));
    expect(calls.patch[0]).toMatchObject({
      dashboard_type: 'SUBDIV',
      scope_mode: 'SUBTREE',
      auto_include: true,
      excluded_offices: ['S-LKM'],
      extra_offices: [],
      permissions: ['inventory.stock.create', 'inventory.stock.view'],
    });
  });

  it('shows Bangla labels', async () => {
    await act(() => i18n.changeLanguage('bn'));
    setup(['br.hrm.manage']);
    expect(await screen.findByText('ব্যবহারকারী ও রোল')).toBeInTheDocument();
    expect(screen.getAllByText('সক্রিয়').length).toBeGreaterThan(0);
  });
});
