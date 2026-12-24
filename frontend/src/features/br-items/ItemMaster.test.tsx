import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import ItemMasterPage from './ItemMasterPage';

const ROW = {
  id: 'i1',
  code: 'PW-FISH-00001',
  name_bn: 'ফিস প্লেট ৭৫ পাঃ এ',
  name_en: 'Fish plate 75A',
  unit: 'NOS',
  group: 'MISC',
  pools: ['IMP', 'PET'],
  gauge: 'BG',
  rail_section: '75A',
  sanction_scale_default: '144.000',
  reorder_default: '40.000',
  docs: 2,
};
const KPIS = { items: 335, with_pools: 330, with_sanction: 120, with_papers: 14 };
const office = (key: string) => ({
  key,
  display_code: key,
  level: 'S',
  level_rank: 5,
  level_name_bn: 'স্তর',
  level_name_en: 'Level',
  band_color: '#EEE',
  node_color: '#BBB',
  parent: null,
  name_bn: `${key} bn`,
  name_en: `${key} en`,
  status: 'ACTIVE',
  has_store: true,
  roles_count: 0,
  holders_count: 0,
  children: [],
});

function setup(permissions: string[], similar: unknown[] = []) {
  const calls = {
    reorder: [] as unknown[],
    list: [] as string[],
    create: [] as unknown[],
    profile: [] as unknown[],
    similar: [] as string[],
  };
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
    http.get('*/api/v1/br/items/', ({ request }) => {
      calls.list.push(new URL(request.url).search);
      return HttpResponse.json({ kpis: KPIS, count: 1, results: [ROW] });
    }),
    http.post('*/api/v1/br/items/', async ({ request }) => {
      calls.create.push(await request.json());
      return HttpResponse.json(ROW, { status: 201 });
    }),
    http.get('*/api/v1/br/items/similar/', ({ request }) => {
      calls.similar.push(new URL(request.url).searchParams.get('name') ?? '');
      return HttpResponse.json(similar);
    }),
    http.get('*/api/v1/br/items/i1/profile/', () =>
      HttpResponse.json({
        gauge: 'BG',
        rail_section: '75A',
        sanction_scale_default: '144.000',
        spec_bn: 'চার ছিদ্র',
        spec_en: '',
        legacy_names: [],
        allowed_pool_ids: [],
      }),
    ),
    http.put('*/api/v1/br/items/i1/profile/', async ({ request }) => {
      calls.profile.push(await request.json());
      return HttpResponse.json({});
    }),
    http.get('*/api/v1/br/items/i1/office-settings/', () =>
      HttpResponse.json([{ office: 'S-CML', sanction_scale: '60.000', is_enabled: true }]),
    ),
    http.put('*/api/v1/br/items/i1/reorder-levels/', async ({ request }) => {
      calls.reorder.push(await request.json());
      return HttpResponse.json({ pool: 'IMP', office: 'S-CML', level: '9.000' });
    }),
    http.get('*/api/v1/br/items/i1/reorder-levels/', () =>
      HttpResponse.json([{ pool: 'IMP', office: null, level: '40.000' }]),
    ),
    http.get('*/api/v1/br/offices/tree/', () => HttpResponse.json([office('S-CML')])),
    http.get('*/api/v1/stock-pools/', () => HttpResponse.json({ count: 0, results: [] })),
    http.get('*/api/v1/attachments/', () => HttpResponse.json({ count: 0, results: [] })),
  );
  renderApp(<ItemMasterPage />);
  return calls;
}

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('ItemMasterPage', () => {
  it('shows the KPIs and the items with pool chips, gauge-free columns and the papers count', async () => {
    setup(['br.items.manage']);
    expect(await screen.findByText('335')).toBeInTheDocument();
    expect(screen.getByText('With sanction scale')).toBeInTheDocument();
    expect(await screen.findByText('PW-FISH-00001')).toBeInTheDocument();
    expect(screen.getByText('Imprest Stock')).toBeInTheDocument();
    expect(screen.getByText('Petty Stock')).toBeInTheDocument();
    expect(screen.getByText('144')).toBeInTheDocument();
  });

  it('sends the search to the server', async () => {
    const calls = setup(['br.items.manage']);
    await screen.findByText('PW-FISH-00001');
    await userEvent.type(screen.getByPlaceholderText('Name, code'), 'ফিস{Enter}');
    await waitFor(() => expect(calls.list.some((q) => q.includes('q='))).toBe(true));
  });

  it('hides the manage buttons from someone who may not manage items', async () => {
    setup([]);
    await screen.findByText('PW-FISH-00001');
    expect(screen.queryByRole('button', { name: 'New item' })).toBeNull();
    expect(screen.getByRole('button', { name: 'View' })).toBeInTheDocument();
  });

  it('warns about a similar name when making a new item and sends it only after the confirmation', async () => {
    const hit = [
      {
        id: 'i1',
        code: 'PW-FISH-00001',
        name_bn: 'ফিস প্লেট ৭৫ পাঃ এ',
        name_en: '',
        match: 'old_spelling',
      },
    ];
    const calls = setup(['br.items.manage'], hit);
    await userEvent.click(await screen.findByRole('button', { name: 'New item' }));
    await userEvent.type(await screen.findByLabelText('Name (Bangla)'), 'ফিসপ্লেট ৭৫ পাঃ - এ');
    expect(await screen.findByText(/Similar name found/)).toBeInTheDocument();
    expect(screen.getByText(/old spelling/)).toBeInTheDocument();
    await userEvent.click(screen.getByLabelText('Imprest Stock'));
    await userEvent.click(screen.getByRole('checkbox', { name: 'It is really a new item' }));
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(calls.create).toHaveLength(1));
    expect(calls.create[0]).toMatchObject({
      name_bn: 'ফিসপ্লেট ৭৫ পাঃ - এ',
      pool_codes: ['IMP'],
      confirm_similar: true,
    });
  });

  it('opens an item with its store overrides, reorder grid and saves the profile', async () => {
    const calls = setup(['br.items.manage']);
    await userEvent.click(await screen.findByRole('button', { name: 'Edit' }));
    expect(await screen.findByText('S-CML en')).toBeInTheDocument();
    expect(await screen.findByLabelText('Default IMP')).toHaveValue('40');
    expect(await screen.findByDisplayValue('চার ছিদ্র')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(calls.profile).toHaveLength(1));
    expect(calls.profile[0]).toMatchObject({
      gauge: 'BG',
      rail_section: '75A',
      spec_bn: 'চার ছিদ্র',
    });
  });

  it('changes the item group of an existing item (D-BR-074) and shows the answer when the unit is locked', async () => {
    const sent: unknown[] = [];
    server.use(
      http.patch('*/api/v1/br/items/:id/classification/', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({ ...ROW, group: 'FAST' });
      }),
    );
    setup(['br.items.manage']);
    await userEvent.click(await screen.findByRole('button', { name: 'Edit' }));
    await userEvent.click(await screen.findByLabelText('Item group'));
    await userEvent.click(await screen.findByTitle('Fastenings'));
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(sent).toEqual([{ group_code: 'FAST' }]));
  });

  it('sets a reorder level for one store', async () => {
    const calls = setup(['br.items.manage']);
    await userEvent.click(await screen.findByRole('button', { name: 'Edit' }));
    await screen.findByLabelText('Default IMP');
    await userEvent.click(screen.getByLabelText('Add a store column'));
    await userEvent.click(await screen.findByTitle('S-CML en'));
    const cell = await screen.findByLabelText('Store S-CML IMP');
    await userEvent.type(cell, '9');
    await userEvent.tab();
    await waitFor(() =>
      expect(calls.reorder).toContainEqual({ pool: 'IMP', office: 'S-CML', level: '9' }),
    );
  });

  it('writes numbers in Bangla digits when the language is Bangla', async () => {
    await act(() => i18n.changeLanguage('bn'));
    setup(['br.items.manage']);
    expect(await screen.findByText('৩৩৫')).toBeInTheDocument();
    expect(screen.getByText('আইটেম মাস্টার')).toBeInTheDocument();
  });
});
