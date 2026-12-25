import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import type { EmployeeRow, OfficeNode } from '@/api/brOrg';
import { GangsPage } from './GangsPage';
import { UserForm } from './UserForm';

const store = (key: string): OfficeNode =>
  ({
    key,
    display_code: key,
    level: 'S',
    level_rank: 5,
    level_name_bn: 'স্টোর',
    level_name_en: 'Store',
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
    has_store: true,
    roles_count: 0,
    holders_count: 0,
    children: [],
  }) as OfficeNode;

const me = (permissions: string[]) => ({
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
});

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('GangsPage', () => {
  it('lists the sections and gangs of the only store a person reaches, with no store picker', async () => {
    const seen: string[] = [];
    server.use(
      http.get('*/api/v1/me/', () => HttpResponse.json(me(['br.hrm.manage_own']))),
      http.get('*/api/v1/br/offices/tree/', () => HttpResponse.json([store('S-CML')])),
      http.get('*/api/v1/br/sections/', ({ request }) => {
        seen.push(new URL(request.url).search);
        return HttpResponse.json({
          count: 1,
          results: [
            {
              id: 's1',
              office: 'S-CML',
              name_bn: 'লাকসাম',
              name_en: 'Laksam – Cumilla',
              km_from: '298.100',
              km_to: '305.400',
              is_active: true,
            },
          ],
        });
      }),
      http.get('*/api/v1/br/gangs/', () =>
        HttpResponse.json({
          count: 1,
          results: [
            {
              id: 'g1',
              office: 'S-CML',
              section: 's1',
              section_name_bn: 'লাকসাম',
              section_name_en: 'Laksam – Cumilla',
              number: '74',
              km_from: '298.100',
              km_to: '301.900',
              mate_count: 1,
              keyman_count: 1,
              wayman_count: 9,
              is_active: true,
            },
          ],
        }),
      ),
    );
    renderApp(<GangsPage />);
    expect(await screen.findByText('74')).toBeInTheDocument();
    expect(screen.getAllByText('Laksam – Cumilla').length).toBeGreaterThan(0);
    expect(screen.getByText('1 / 1 / 9')).toBeInTheDocument();
    expect(seen[0]).toContain('office=S-CML');
    expect(screen.queryByLabelText('Office')).toBeNull();
  });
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

describe('UserForm', () => {
  it('adds the employee and then makes the login with the chosen role', async () => {
    const posts: { employee?: unknown; user?: unknown } = {};
    const sent = answerUploads();
    server.use(
      http.get('*/api/v1/me/', () => HttpResponse.json(me(['br.hrm.manage', 'br.roles.manage']))),
      http.get('*/api/v1/br/designations/', () =>
        HttpResponse.json({
          count: 1,
          results: [
            {
              id: 'd',
              code: 'MATE',
              name_bn: 'মেট',
              name_en: 'Mate',
              staff_type: 'MATE',
              is_active: true,
            },
          ],
        }),
      ),
      http.get('*/api/v1/br/offices/S-CML/roles/', () =>
        HttpResponse.json([{ code: 'REQ-CML', name_bn: 'অনুরোধকারী', name_en: 'Requester' }]),
      ),
      http.post('*/api/v1/br/employees/', async ({ request }) => {
        posts.employee = await request.json();
        return HttpResponse.json({ id: 'new-e' }, { status: 201 });
      }),
      http.post('*/api/v1/br/users/', async ({ request }) => {
        posts.user = await request.json();
        return HttpResponse.json(
          { user_id: 'u', username: '01730000999', link_sent: true },
          { status: 201 },
        );
      }),
    );
    const done = vi.fn();
    renderApp(<UserForm open tree={[store('S-CML')]} onClose={done} />);
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText(/Name \(Bangla\)/), 'নতুন');
    await user.click(screen.getByLabelText(/Designation/));
    await user.click(
      await screen.findByText('Mate', { selector: '.ant-select-item-option-content' }),
    );
    await user.type(screen.getByLabelText(/Mobile/), '01730000999');
    await user.click(screen.getByLabelText(/^Office/));
    await user.click(
      await screen.findByText(/^S-CML en \(S-CML\)/, {
        selector: '.ant-select-item-option-content',
      }),
    );
    await user.click(screen.getByLabelText('Role'));
    await user.click(
      await screen.findByText('REQ-CML — Requester', {
        selector: '.ant-select-item-option-content',
      }),
    );
    const inputs = document.querySelectorAll<HTMLInputElement>('input[type=file]');
    await user.upload(inputs[1]!, new File(['x'], 's.png', { type: 'image/png' }));
    await user.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(done).toHaveBeenCalled());
    expect(sent).toEqual(['employees/new-e/signature/ s.png']);
    expect(posts.employee).toMatchObject({
      name_bn: 'নতুন',
      designation: 'MATE',
      office: 'S-CML',
      mobile: '01730000999',
    });
    expect(posts.user).toEqual({ employee: 'new-e', roles: ['REQ-CML'] });
  });

  it('moves a person to another office, with the roles there on the same login', async () => {
    const calls: Record<string, unknown> = {};
    server.use(
      http.get('*/api/v1/me/', () => HttpResponse.json(me(['br.hrm.manage', 'br.roles.manage']))),
      http.get('*/api/v1/br/designations/', () => HttpResponse.json({ count: 0, results: [] })),
      http.get('*/api/v1/br/gangs/', () => HttpResponse.json({ count: 0, results: [] })),
      http.get('*/api/v1/br/offices/:office/roles/', ({ params }) =>
        HttpResponse.json([
          { code: `SK-${String(params.office).slice(2)}`, name_bn: 'কিপার', name_en: 'Keeper' },
        ]),
      ),
      http.patch('*/api/v1/br/employees/e1/', async ({ request }) => {
        calls.patch = await request.json();
        return HttpResponse.json({ id: 'e1' });
      }),
      http.put('*/api/v1/br/users/u1/roles/', async ({ request }) => {
        calls.roles = await request.json();
        return HttpResponse.json({ roles: ['SK-LKM'] });
      }),
    );
    const done = vi.fn();
    const person = {
      id: 'e1',
      name_bn: 'শাহানা',
      name_en: 'Shahana',
      designation: 'CO',
      office: 'S-CML',
      mobile: '+8801819000456',
      email: null,
      employee_no: null,
      gang: null,
      user_id: 'u1',
      has_login: true,
      login_active: true,
      roles: [{ code: 'SK-CML', role_type: 'END_USER', office: 'S-CML' }],
    } as unknown as EmployeeRow;
    renderApp(
      <UserForm open person={person} tree={[store('S-CML'), store('S-LKM')]} onClose={done} />,
    );
    const user = userEvent.setup();
    expect(await screen.findByText('Edit user')).toBeInTheDocument();
    expect(screen.getByLabelText(/Name \(English\)/)).toHaveValue('Shahana');
    await user.click(screen.getByLabelText(/^Office/));
    await user.click(
      await screen.findByText(/^S-LKM en/, { selector: '.ant-select-item-option-content' }),
    );
    await user.click(await screen.findByLabelText(/^Role/));
    await user.click(
      await screen.findByText('SK-LKM — Keeper', { selector: '.ant-select-item-option-content' }),
    );
    await user.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(done).toHaveBeenCalled());
    expect(calls.patch).toMatchObject({ office: 'S-LKM', gang: null, mobile: '+8801819000456' });
    expect(calls.roles).toEqual({ roles: ['SK-LKM'] });
  });

  it('without br.hrm.manage there is no role field and no login is made', async () => {
    server.use(
      http.get('*/api/v1/me/', () => HttpResponse.json(me(['br.hrm.manage_own']))),
      http.get('*/api/v1/br/designations/', () => HttpResponse.json({ count: 0, results: [] })),
    );
    renderApp(<UserForm open tree={[store('S-CML')]} onClose={() => undefined} />);
    await screen.findByLabelText(/Name \(Bangla\)/);
    await waitFor(() => expect(screen.queryByLabelText('Role')).toBeNull());
  });
});
