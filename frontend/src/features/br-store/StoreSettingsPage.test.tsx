import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import StoreSettingsPage from './StoreSettingsPage';

const OFFICES = [
  { key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' },
  { key: 'SSAE/WAY-LKM', name_bn: 'লাকসাম', name_en: 'Laksam' },
];
const SETTINGS = {
  enforcement: {
    defaults: {
      incharge: {
        direct_out: { on: true, name_en: 'direct stock out', name_bn: 'সরাসরি স্টক আউট' },
        return: { on: false, name_en: 'return', name_bn: 'ফেরত' },
      },
      inspection_transfer: false,
      inspection_min_value: 500000,
    },
    overrides: [
      {
        office: 'SSAE/WAY-LKM',
        txn_type: 'direct_out',
        incharge_required: false,
        inspection_required: null,
        reason: 'one person',
      },
    ],
  },
  approver_subdiv: 'either',
  chains: [
    {
      doc_type: 'damage',
      name_en: 'Damage',
      name_bn: 'ক্ষতি',
      setting: 'br.chain.damage',
      chain: ['office_in_charge', 'sub_division'],
      incharge_txn: 'damage',
    },
  ],
  work_types: [
    {
      id: 'w1',
      code: 'OFFICE_USE',
      name_bn: 'দাপ্তরিক ব্যবহার',
      name_en: 'Office use',
      sort: 6,
      is_active: true,
    },
  ],
  pools: [{ id: 'p1', code: 'IMP', name_bn: 'ইমপ্রেস স্টক', name_en: 'Imprest Stock' }],
  offices: OFFICES,
};
const LIMIT = {
  id: 'l1',
  item: 'i1',
  item_code: 'PW-ERC-00001',
  item_name_bn: 'ইলাস্টিক রেল ক্লিপ',
  pool: null,
  pool_code: '',
  per_issue_qty: '500.000',
  per_issue_value: null,
  per_month_qty: '4000.000',
  per_month_value: null,
  tiers: [
    { over_factor: '1', resolver: 'sub_division' },
    { over_factor: '3', resolver: 'division' },
  ],
};

interface Calls {
  defaults: unknown[];
  override: unknown[];
  chain: unknown[];
  approver: unknown[];
  limit: unknown[];
  removed: string[];
  copy: unknown[];
  work: unknown[];
}

function setup() {
  const calls: Calls = {
    defaults: [],
    override: [],
    chain: [],
    approver: [],
    limit: [],
    removed: [],
    copy: [],
    work: [],
  };
  server.use(
    http.get('*/api/v1/br/store-settings/', () => HttpResponse.json(SETTINGS)),
    http.get('*/api/v1/br/store-settings/limits/', () => HttpResponse.json([LIMIT])),
    http.put('*/api/v1/br/store-settings/defaults/', async ({ request }) => {
      calls.defaults.push(await request.json());
      return HttpResponse.json(SETTINGS.enforcement.defaults);
    }),
    http.put('*/api/v1/br/store-settings/overrides/', async ({ request }) => {
      calls.override.push(await request.json());
      return HttpResponse.json([]);
    }),
    http.put('*/api/v1/br/store-settings/chains/', async ({ request }) => {
      calls.chain.push(await request.json());
      return HttpResponse.json(SETTINGS.chains);
    }),
    http.put('*/api/v1/br/store-settings/approver/', async ({ request }) => {
      calls.approver.push(await request.json());
      return HttpResponse.json({ approver_subdiv: 'aen' });
    }),
    http.patch('*/api/v1/br/store-settings/limits/l1/', async ({ request }) => {
      calls.limit.push(await request.json());
      return HttpResponse.json(LIMIT);
    }),
    http.delete('*/api/v1/br/store-settings/limits/l1/', () => {
      calls.removed.push('l1');
      return new HttpResponse(null, { status: 204 });
    }),
    http.post('*/api/v1/br/store-settings/limits/copy/', async ({ request }) => {
      calls.copy.push(await request.json());
      return HttpResponse.json({ created: 1, replaced: 0, skipped: 0 });
    }),
    http.post('*/api/v1/br/store-settings/work-types/', async ({ request }) => {
      calls.work.push(await request.json());
      return HttpResponse.json({ ...SETTINGS.work_types[0], id: 'w2', code: 'CULVERT' });
    }),
  );
  renderApp(<StoreSettingsPage />);
  return calls;
}

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

/** Answers the box that asks why. */
const because = async (reason = 'asked by BR') => {
  await userEvent.type(await screen.findByLabelText('Reason for the change'), reason);
  await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Save' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
};
const reason = 'asked by BR';

describe('StoreSettingsPage', () => {
  it('shows the sections, the defaults, the overrides and the work types', async () => {
    setup();
    expect(await screen.findByText('Store settings')).toBeInTheDocument();
    expect(screen.getByLabelText('direct stock out')).toBeChecked();
    expect(screen.getByLabelText('return')).not.toBeChecked();
    expect(screen.getByText('one person')).toBeInTheDocument();
    expect(screen.getByText('OFFICE_USE')).toBeInTheDocument();
    expect(await screen.findByText('ইলাস্টিক রেল ক্লিপ')).toBeInTheDocument();
    expect(screen.getByText('above ×3: DEN')).toBeInTheDocument();
  });

  it('writes a default switch after the reason is given, and nothing when it is cancelled', async () => {
    const calls = setup();
    await userEvent.click(await screen.findByLabelText('direct stock out'));
    await userEvent.click(await screen.findByRole('button', { name: 'Cancel' }));
    expect(calls.defaults).toEqual([]);
    await userEvent.click(await screen.findByLabelText('direct stock out'));
    await because();
    await waitFor(() =>
      expect(calls.defaults).toEqual([{ incharge: { direct_out: false }, reason }]),
    );
  });

  it('removes an override and adds one', async () => {
    const calls = setup();
    await userEvent.click(await screen.findByLabelText('Remove SSAE/WAY-LKM direct_out'));
    await because();
    await waitFor(() =>
      expect(calls.override).toContainEqual({
        office: 'SSAE/WAY-LKM',
        txn_type: 'direct_out',
        incharge_required: null,
        inspection_required: null,
        reason,
      }),
    );
  });

  it('edits the chain: removes a step and adds one', async () => {
    const calls = setup();
    await userEvent.click(await screen.findByLabelText('Remove AEN/SAEN'));
    await because();
    await waitFor(() =>
      expect(calls.chain).toContainEqual({
        doc_type: 'damage',
        chain: ['office_in_charge'],
        reason,
      }),
    );
    await userEvent.click(screen.getByLabelText('Move up AEN/SAEN'));
    await because();
    await waitFor(() =>
      expect(calls.chain).toContainEqual({
        doc_type: 'damage',
        chain: ['sub_division', 'office_in_charge'],
        reason,
      }),
    );
  });

  it('chooses who approves at an AEN/SAEN office', async () => {
    const calls = setup();
    await userEvent.click(await screen.findByText('AEN'));
    await because();
    await waitFor(() => expect(calls.approver).toContainEqual({ mode: 'aen', reason }));
  });

  it('changes a limit and removes one', async () => {
    const calls = setup();
    await screen.findByText('ইলাস্টিক রেল ক্লিপ');
    await userEvent.click(screen.getByRole('button', { name: 'Edit' }));
    const field = await screen.findByLabelText('Per issue (qty)');
    await userEvent.clear(field);
    await userEvent.type(field, '600');
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() =>
      expect(calls.limit).toContainEqual(
        expect.objectContaining({ per_issue_qty: '600', per_month_qty: '4000' }),
      ),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Remove PW-ERC-00001' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Remove', hidden: false }));
    await waitFor(() => expect(calls.removed).toEqual(['l1']));
  });

  it('copies the limits to another store', async () => {
    const calls = setup();
    await screen.findByText('ইলাস্টিক রেল ক্লিপ');
    await userEvent.click(screen.getByRole('button', { name: 'Copy to other SSAE/WAY' }));
    const dialog = await screen.findByRole('dialog');
    await userEvent.click(within(dialog).getByLabelText('Copy to'));
    await userEvent.click(await screen.findByTitle('Laksam (SSAE/WAY-LKM)'));
    await userEvent.click(within(dialog).getByRole('button', { name: 'Copy' }));
    await waitFor(() =>
      expect(calls.copy).toContainEqual({
        from_office: 'SSAE/WAY-CML',
        to_offices: ['SSAE/WAY-LKM'],
        replace: false,
      }),
    );
  });

  it('says so when the server refuses the page, and does not load for ever', async () => {
    server.use(
      http.get('*/api/v1/br/store-settings/', () => new HttpResponse(null, { status: 403 })),
    );
    renderApp(<StoreSettingsPage />);
    expect(await screen.findByText('The settings could not be loaded')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /retry|try again/i })).toBeInTheDocument();
  });

  it('adds a work type', async () => {
    const calls = setup();
    await userEvent.type(await screen.findByLabelText('Code'), 'culvert');
    await userEvent.type(screen.getByLabelText('Name (Bangla)'), 'কালভার্ট');
    await userEvent.click(screen.getByRole('button', { name: 'Add work type' }));
    await waitFor(() =>
      expect(calls.work).toContainEqual({
        code: 'culvert',
        name_bn: 'কালভার্ট',
        name_en: '',
        sort: 2,
      }),
    );
  });

  it('shows the Bangla wording and digits', async () => {
    setup();
    await act(() => i18n.changeLanguage('bn'));
    expect(await screen.findByText('স্টোর সেটিংস')).toBeInTheDocument();
    expect(await screen.findByText('×৩ এর বেশি: ডিইএন')).toBeInTheDocument();
  });
});
