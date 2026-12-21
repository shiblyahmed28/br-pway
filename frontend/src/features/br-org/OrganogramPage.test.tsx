import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import type { OfficeNode, OfficeRole } from '@/api/brOrg';
import { allowedActions } from './OfficeDrawer';
import { OrganogramPage } from './OrganogramPage';

const node = (
  key: string,
  rank: number,
  children: OfficeNode[] = [],
  extra: Partial<OfficeNode> = {},
): OfficeNode => ({
  key,
  display_code: key.split('-').pop() ?? key,
  level: `L${rank}`,
  level_rank: rank,
  level_name_bn: `স্তর ${rank}`,
  level_name_en: `Level ${rank}`,
  band_color: '#EEEEEE',
  node_color: '#BBBBBB',
  parent: null,
  name_bn: `${key} বাংলা`,
  name_en: `${key} English`,
  status: 'ACTIVE',
  station_code: null,
  lat: null,
  lon: null,
  address: 'Station Road',
  phone: '',
  email: '',
  sort: 0,
  has_store: false,
  roles_count: 2,
  holders_count: 0,
  children,
  ...extra,
});

const TREE = [
  node('HQ', 1, [
    node('CE-E', 2, [
      node('DEN1', 3, [
        node('SUBDIV-CML', 4, [
          node('SSAE/WAY-CML', 5, [], { has_store: true, holders_count: 2 }),
          node('SSAE/WAY-NEW', 5, [], { has_store: true, status: 'PROPOSED' }),
        ]),
      ]),
    ]),
    node('CE-W', 2, []),
  ]),
];

const ROLES: OfficeRole[] = [
  {
    code: 'SSAE-CML',
    name_bn: 'এসএসএই',
    name_en: 'SSAE',
    is_active: true,
    office: 'SSAE/WAY-CML',
    post: 'SSAE',
    role_type: 'END_USER',
    dashboard_type: 'STORE',
    scope_mode: 'SELF',
    auto_include: false,
    own_records_only: false,
    map_view: false,
    map_edit: false,
    permissions: [],
    extra_offices: [],
    excluded_offices: [],
    reaches_stores: 1,
    holders: [
      {
        user_id: 'u1',
        employee_id: 'e1',
        name_bn: 'মোঃ রফিকুল ইসলাম',
        name_en: 'Md. Rafiqul Islam',
        designation_bn: 'এসএসএই',
        designation_en: 'SSAE/Way',
        mobile: '+8801711000121',
        email: null,
      },
    ],
  },
  {
    ...({} as OfficeRole),
    code: 'SK-CML',
    name_bn: 'sk',
    name_en: 'SK',
    is_active: true,
    office: 'SSAE/WAY-CML',
    post: 'SK',
    role_type: 'END_USER',
    dashboard_type: 'STORE',
    scope_mode: 'SELF',
    auto_include: false,
    own_records_only: false,
    map_view: false,
    map_edit: false,
    permissions: [],
    extra_offices: [],
    excluded_offices: [],
    reaches_stores: 1,
    holders: [],
  },
];

function setup(permissions: string[]) {
  const rolesCalls: string[] = [];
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
    http.get('*/api/v1/br/offices/SSAE/WAY-CML/roles/', ({ request }) => {
      rolesCalls.push(request.url);
      return HttpResponse.json(ROLES);
    }),
    http.get('*/api/v1/br/offices/SSAE/WAY-CML/', () =>
      HttpResponse.json({
        ...TREE[0]!.children[0]!.children[0]!.children[0]!.children[0]!,
        children: undefined,
      }),
    ),
  );
  renderApp(<OrganogramPage />);
  return { rolesCalls };
}

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('allowedActions', () => {
  it('maps each permission to one group of actions', () => {
    expect(allowedActions(() => false)).toEqual({
      manageOffice: false,
      manageRoles: false,
      manageUsers: false,
    });
    expect(allowedActions((c) => c === 'br.org.manage')).toEqual({
      manageOffice: true,
      manageRoles: false,
      manageUsers: false,
    });
    expect(allowedActions((c) => c === 'br.roles.manage').manageRoles).toBe(true);
    expect(allowedActions((c) => c === 'br.hrm.manage').manageUsers).toBe(true);
  });
});

describe('OrganogramPage', () => {
  it('draws every office, the legend counts and the zone filter', async () => {
    setup(['br.org.view']);
    expect(await screen.findByTestId('org-node-SSAE/WAY-CML')).toBeInTheDocument();
    for (const key of ['HQ', 'CE-E', 'CE-W', 'DEN1', 'SUBDIV-CML', 'SSAE/WAY-NEW']) {
      expect(screen.getByTestId(`org-node-${key}`)).toBeInTheDocument();
    }
    expect(screen.getByText('Existing SSAE/WAY: 1')).toBeInTheDocument();
    expect(screen.getByText('Proposed: 1')).toBeInTheDocument();
    expect(screen.getByText('2 users')).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(screen.getAllByText('CE-W English')[0]!);
    await waitFor(() => expect(screen.queryByTestId('org-node-SSAE/WAY-CML')).toBeNull());
    expect(screen.getByTestId('org-node-CE-W')).toBeInTheDocument();
  });

  it('a read-only viewer sees the office information, no roles and no actions', async () => {
    const { rolesCalls } = setup(['br.org.view']);
    const user = userEvent.setup();
    await user.click(await screen.findByTestId('org-node-SSAE/WAY-CML'));
    expect(await screen.findByText('Station Road')).toBeInTheDocument();
    expect(screen.getByText('Roles are shown to people who may manage them.')).toBeInTheDocument();
    for (const label of [
      'New office',
      'New role',
      'Edit office',
      'Child office',
      'Deactivate',
      'Assign user',
    ]) {
      expect(screen.queryByRole('button', { name: new RegExp(label) })).toBeNull();
    }
    expect(rolesCalls).toHaveLength(0);
  });

  it('an admin sees roles with their holders, a vacant role and every action', async () => {
    setup(['br.org.view', 'br.org.manage', 'br.roles.manage', 'br.hrm.manage']);
    const user = userEvent.setup();
    await user.click(await screen.findByTestId('org-node-SSAE/WAY-CML'));
    const ssae = await screen.findByTestId('role-SSAE-CML');
    expect(within(ssae).getByText('Md. Rafiqul Islam')).toBeInTheDocument();
    expect(within(ssae).getByText(/\+8801711000121/)).toBeInTheDocument();
    const sk = screen.getByTestId('role-SK-CML');
    expect(within(sk).getByText('Vacant: nobody holds this role')).toBeInTheDocument();
    expect(within(sk).getByRole('button', { name: 'Assign user' })).toBeInTheDocument();
    for (const label of ['New office', 'New role', 'Edit office', 'Child office', 'Deactivate']) {
      expect(screen.getAllByRole('button', { name: new RegExp(label) }).length).toBeGreaterThan(0);
    }
  });

  it('shows no assign button without br.hrm.manage', async () => {
    setup(['br.org.view', 'br.org.manage', 'br.roles.manage']);
    const user = userEvent.setup();
    await user.click(await screen.findByTestId('org-node-SSAE/WAY-CML'));
    const sk = await screen.findByTestId('role-SK-CML');
    expect(within(sk).queryByRole('button', { name: 'Assign user' })).toBeNull();
  });

  it('shows Bangla labels when the language is Bangla', async () => {
    await act(() => i18n.changeLanguage('bn'));
    setup(['br.org.view', 'br.org.manage']);
    expect(await screen.findByText('অফিস কাঠামো (অর্গানোগ্রাম)')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /নতুন অফিস/ })).toBeInTheDocument();
  });
});
