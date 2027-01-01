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
        direct_in: { on: true, name_en: 'direct stock in', name_bn: 'সরাসরি স্টক ইন' },
        return: { on: false, name_en: 'return', name_bn: 'ফেরত' },
      },
      inspection_transfer: false,
      inspection_min_value: 500000,
    },
    overrides: [
      {
        office: 'SSAE/WAY-LKM',
        txn_type: 'direct_in',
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
  office: '',
  post: 'MATE',
  employee: null,
  employee_name_bn: '',
  employee_name_en: '',
  item: 'i1',
  item_code: 'PW-ERC-00001',
  item_name_bn: 'ইলাস্টিক রেল ক্লিপ',
  item_name_en: 'Elastic rail clip',
  pool: null,
  pool_code: '',
  per_issue: '200.000',
  per_month: '800.000',
};
const OWN = {
  ...LIMIT,
  id: 'l2',
  office: 'SSAE/WAY-CML',
  post: '',
  employee: 'e1',
  employee_name_bn: 'আবদুল করিম',
  employee_name_en: 'Abdul Karim',
  item: null,
  item_code: '',
  item_name_bn: '',
  item_name_en: '',
  pool: 'p1',
  pool_code: 'IMP',
  per_issue: '7.500',
  per_month: null,
};
const REPORT = {
  rows: 2,
  errors: [],
  changes: [
    {
      row: 2,
      store: '',
      post: 'MATE',
      person_mobile: '',
      item_code: 'PW-ERC-00001',
      category: '',
      per_issue: '250',
      per_month: '800',
      was: { per_issue: '200.000', per_month: '800.000' },
      action: 'changed',
    },
  ],
  created: 0,
  changed: 1,
  same: 1,
  saved: false,
};

interface Calls {
  defaults: unknown[];
  override: unknown[];
  chain: unknown[];
  approver: unknown[];
  limit: unknown[];
  added: unknown[];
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
    added: [],
    removed: [],
    copy: [],
    work: [],
  };
  server.use(
    http.get('*/api/v1/br/store-settings/', () => HttpResponse.json(SETTINGS)),
    http.get('*/api/v1/br/store-settings/memo/', () =>
      HttpResponse.json({ formats: {}, kinds: ['MAIN'], today: '2026-12-31', stores: [] }),
    ),
    http.get('*/api/v1/br/store-settings/limits/', ({ request }) =>
      HttpResponse.json(
        new URL(request.url).searchParams.get('office')
          ? [OWN, { ...LIMIT, id: 'l3', office: 'SSAE/WAY-CML' }]
          : [LIMIT],
      ),
    ),
    http.post('*/api/v1/br/store-settings/limits/', async ({ request }) => {
      calls.added.push(await request.json());
      return HttpResponse.json(LIMIT, { status: 201 });
    }),
    http.get('*/api/v1/br/employees/', () =>
      HttpResponse.json({
        count: 1,
        results: [
          { id: 'e1', name_bn: 'আবদুল করিম', name_en: 'Abdul Karim', office: 'SSAE/WAY-CML' },
        ],
      }),
    ),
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
    expect(screen.getByLabelText('direct stock in')).toBeChecked();
    expect(screen.getByLabelText('return')).not.toBeChecked();
    expect(screen.getByText('one person')).toBeInTheDocument();
    expect(screen.getByText('OFFICE_USE')).toBeInTheDocument();
    expect(await screen.findByText('Elastic rail clip')).toBeInTheDocument();
    expect(screen.getByRole('cell', { name: 'Mate' })).toBeInTheDocument();
    expect(screen.getByRole('cell', { name: '800' })).toBeInTheDocument();
  });

  it('writes a default switch after the reason is given, and nothing when it is cancelled', async () => {
    const calls = setup();
    await userEvent.click(await screen.findByLabelText('direct stock in'));
    await userEvent.click(await screen.findByRole('button', { name: 'Cancel' }));
    expect(calls.defaults).toEqual([]);
    await userEvent.click(await screen.findByLabelText('direct stock in'));
    await because();
    await waitFor(() =>
      expect(calls.defaults).toEqual([{ incharge: { direct_in: false }, reason }]),
    );
  });

  it('removes an override and adds one', async () => {
    const calls = setup();
    await userEvent.click(await screen.findByLabelText('Remove SSAE/WAY-LKM direct_in'));
    await because();
    await waitFor(() =>
      expect(calls.override).toContainEqual({
        office: 'SSAE/WAY-LKM',
        txn_type: 'direct_in',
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
    await screen.findByText('Elastic rail clip');
    await userEvent.click(screen.getByRole('button', { name: 'Edit' }));
    const field = await screen.findByLabelText('Per issue');
    await userEvent.clear(field);
    await userEvent.type(field, '600');
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() =>
      expect(calls.limit).toContainEqual(
        expect.objectContaining({ per_issue: '600', per_month: '800' }),
      ),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Remove Mate PW-ERC-00001' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Remove', hidden: false }));
    await waitFor(() => expect(calls.removed).toEqual(['l1']));
  });

  const pickOption = async (label: string, option: string) => {
    await userEvent.click(screen.getByLabelText(label));
    await userEvent.click(await screen.findByTitle(option));
  };

  it("shows one store's own limits, a person's with their name", async () => {
    setup();
    await screen.findByText('Elastic rail clip');
    await userEvent.click(document.querySelector('#s-lim .ant-select')!);
    await userEvent.click(await screen.findByTitle('Cumilla (SSAE/WAY-CML)'));
    expect(await screen.findByText('Abdul Karim (one person)')).toBeInTheDocument();
    expect(screen.getByRole('cell', { name: '7.5' })).toBeInTheDocument();
  });

  it('adds a limit for a post and for one person', async () => {
    const calls = setup();
    await screen.findByText('Elastic rail clip');
    await userEvent.click(screen.getByRole('button', { name: 'Add limit' }));
    const dialog = await screen.findByRole('dialog');
    const save = within(dialog).getByRole('button', { name: 'Save' });
    await pickOption('Limit for', 'A category');
    await pickOption('Choose a category', 'Imprest Stock');
    expect(save).toBeDisabled(); // no number yet
    await userEvent.type(within(dialog).getByLabelText('Per month'), '90');
    await userEvent.click(within(dialog).getByLabelText('For whom'));
    await userEvent.click(
      await screen.findByText('one person', { selector: '.ant-select-item-option-content' }),
    );
    expect(save).toBeDisabled(); // nobody chosen yet
    await userEvent.type(within(dialog).getByLabelText('Search a person'), 'Karim');
    await userEvent.click(await screen.findByTitle('Abdul Karim (SSAE/WAY-CML)'));
    await userEvent.click(save);
    await waitFor(() =>
      expect(calls.added).toEqual([
        { office: '', employee: 'e1', pool: 'p1', per_issue: null, per_month: '90' },
      ]),
    );
  });

  /** The mock server cannot read a file in jsdom: this answers the upload itself. */
  const excelAnswers = (report: object) => {
    const files: string[] = [];
    const real = globalThis.fetch;
    vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
      if (!(init?.body instanceof FormData)) return real(input, init);
      const url = input instanceof Request ? input.url : input.toString();
      const check = url.endsWith('/limits/excel/?check=1');
      files.push(check ? 'check' : 'save');
      return Promise.resolve(Response.json({ ...REPORT, saved: !check, ...report }));
    });
    return files;
  };
  afterEach(() => vi.restoreAllMocks());
  const give = (dialog: HTMLElement, file: File) =>
    userEvent
      .setup({ applyAccept: false })
      .upload(dialog.querySelector<HTMLInputElement>('input[type=file]')!, file);

  it('shows what an Excel file would change before it is saved', async () => {
    setup();
    const files = excelAnswers({});
    await screen.findByText('Elastic rail clip');
    await userEvent.click(screen.getByRole('button', { name: 'Bring in Excel' }));
    const dialog = await screen.findByRole('dialog');
    const save = within(dialog).getByRole('button', { name: 'Save these limits' });
    expect(save).toBeDisabled();
    const file = new File(['x'], 'limits.xlsx');
    await give(dialog, file);
    expect(await within(dialog).findByText('0 new, 1 changed, 1 unchanged')).toBeInTheDocument();
    expect(within(dialog).getByText('200 → 250')).toBeInTheDocument();
    expect(files).toEqual(['check']);
    await userEvent.click(save);
    await waitFor(() => expect(files).toEqual(['check', 'save']));
  });

  it('names the wrong rows of an Excel file and saves nothing', async () => {
    setup();
    excelAnswers({ changes: [], errors: [{ row: 3, column: 'item_code' }] });
    await screen.findByText('Elastic rail clip');
    await userEvent.click(screen.getByRole('button', { name: 'Bring in Excel' }));
    const dialog = await screen.findByRole('dialog');
    await give(dialog, new File(['x'], 'l.xlsx'));
    expect(await within(dialog).findByText('Row 3: no such item')).toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'Save these limits' })).toBeDisabled();
  });

  it('copies the limits to another store', async () => {
    const calls = setup();
    await screen.findByText('Elastic rail clip');
    await userEvent.click(document.querySelector('#s-lim .ant-select')!);
    await userEvent.click(await screen.findByTitle('Cumilla (SSAE/WAY-CML)'));
    await screen.findByText('Abdul Karim (one person)');
    await userEvent.click(screen.getByRole('button', { name: 'Copy to other SSAE/WAY' }));
    const dialog = await screen.findByRole('dialog');
    await userEvent.click(within(dialog).getByLabelText('Copy to'));
    await userEvent.click((await screen.findAllByTitle('Laksam (SSAE/WAY-LKM)')).at(-1)!);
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
    expect(await screen.findByRole('cell', { name: '৮০০' })).toBeInTheDocument();
  });
});
