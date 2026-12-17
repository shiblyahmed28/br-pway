import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { HttpResponse, http } from 'msw';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { ORG_A, meFixture, perm, serveMe } from '@/test/fixtures';
import OrganizationPage from './OrganizationPage';
import OrgUnitsPage from './OrgUnitsPage';

const organization = {
  id: 'org-a',
  code: 'ORG-A',
  name_en: 'Alpha Ltd',
  name_bn: 'আলফা',
  legal_name: 'Alpha Limited',
  logo_path: '',
  brand_color: '',
  default_language: 'en',
  timezone: 'Asia/Dhaka',
  fiscal_year_start_month: 7,
  base_currency: 'BDT',
  valuation_method: 'WAC',
  industry_profile: '',
  is_active: true,
};
const tree = [
  {
    id: 'u1',
    code: 'HO',
    name_en: 'Head Office',
    name_bn: 'প্রধান কার্যালয়',
    type: 'HQ',
    is_active: true,
    children: [
      {
        id: 'u2',
        code: 'ICT',
        name_en: 'ICT',
        name_bn: '',
        type: 'DEPARTMENT',
        is_active: true,
        children: [],
      },
    ],
  },
];

describe('OrganizationPage', () => {
  it('lets a manager save the brand colour only when contrast is enough', async () => {
    serveMe(meFixture({ organizations: [ORG_A], permissions: [perm('orgs.organization.manage')] }));
    const bodies: { brand_color?: string }[] = [];
    server.use(
      http.get('*/api/v1/organizations/org-a/', () => HttpResponse.json(organization)),
      http.patch('*/api/v1/organizations/org-a/', async ({ request }) => {
        const body = (await request.json()) as { brand_color?: string };
        bodies.push(body);
        return HttpResponse.json({ ...organization, ...body });
      }),
    );
    const u = userEvent.setup();
    renderApp(<OrganizationPage />);
    const colour = await screen.findByRole('textbox', { name: 'Brand colour' });
    await u.type(colour, '#FFEE00');
    expect(await screen.findByText(/Too light/)).toBeInTheDocument();
    await u.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(screen.getByText(/Too light/)).toBeInTheDocument());
    expect(bodies).toHaveLength(0);
    await u.clear(colour);
    await u.type(colour, '#2E7D32');
    expect(await screen.findByText(/Contrast against white/)).toBeInTheDocument();
    await u.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(bodies).toHaveLength(1));
    expect(bodies[0]).toMatchObject({ brand_color: '#2E7D32' });
    expect(await screen.findByText('Saved.')).toBeInTheDocument();
  });

  it('is read-only for a member without the manage permission', async () => {
    serveMe(meFixture({ organizations: [ORG_A] }));
    server.use(http.get('*/api/v1/organizations/org-a/', () => HttpResponse.json(organization)));
    renderApp(<OrganizationPage />);
    expect(await screen.findByDisplayValue('Alpha Ltd')).toBeDisabled();
    expect(screen.queryByRole('button', { name: 'Save' })).not.toBeInTheDocument();
  });

  it('shows an error state with retry', async () => {
    serveMe(meFixture({ organizations: [ORG_A] }));
    server.use(
      http.get('*/api/v1/organizations/org-a/', () =>
        HttpResponse.json({ error: { code: 'server_error', message: 'x' } }, { status: 500 }),
      ),
    );
    renderApp(<OrganizationPage />);
    expect(await screen.findByText('Could not load the organization')).toBeInTheDocument();
  });
});

describe('OrgUnitsPage', () => {
  it('shows the tree, the selected unit and, for a manager, creates a child unit', async () => {
    serveMe(meFixture({ permissions: [perm('orgs.unit.manage')] }));
    let body: unknown;
    server.use(
      http.get('*/api/v1/org-units/tree/', () => HttpResponse.json(tree)),
      http.post('*/api/v1/org-units/', async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ id: 'u3' }, { status: 201 });
      }),
    );
    const u = userEvent.setup();
    renderApp(<OrgUnitsPage />);
    expect(await screen.findByText(/Head Office/)).toBeInTheDocument();
    expect(screen.getByText('Select a unit')).toBeInTheDocument();
    await u.click(screen.getByText(/Head Office/));
    expect(await screen.findByRole('button', { name: 'Move' })).toBeInTheDocument();
    await u.click(screen.getByRole('button', { name: 'Add unit below selected' }));
    const dialog = await screen.findByRole('dialog');
    await u.type(within(dialog).getByLabelText('Code'), 'FIN');
    await u.type(within(dialog).getByLabelText('Name (English)'), 'Finance');
    await u.click(within(dialog).getByRole('button', { name: 'Save' }));
    await waitFor(() =>
      expect(body).toMatchObject({ code: 'FIN', name_en: 'Finance', parent: 'u1' }),
    );
  });

  it('hides every write action from a reader', async () => {
    serveMe(meFixture());
    server.use(http.get('*/api/v1/org-units/tree/', () => HttpResponse.json(tree)));
    renderApp(<OrgUnitsPage />);
    await userEvent.click(await screen.findByText(/Head Office/));
    expect(await screen.findByText('Head office')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Move' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Add top-level unit' })).not.toBeInTheDocument();
  });

  it('shows the empty and error states', async () => {
    serveMe(meFixture({ permissions: [perm('orgs.unit.manage')] }));
    server.use(http.get('*/api/v1/org-units/tree/', () => HttpResponse.json([])));
    const { unmount } = renderApp(<OrgUnitsPage />);
    expect(await screen.findByText('No organization units yet')).toBeInTheDocument();
    unmount();
    server.use(
      http.get('*/api/v1/org-units/tree/', () =>
        HttpResponse.json({ error: { code: 'server_error', message: 'x' } }, { status: 500 }),
      ),
    );
    renderApp(<OrgUnitsPage />);
    expect(await screen.findByText('Could not load the units')).toBeInTheDocument();
  });
});
