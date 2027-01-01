import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import DirectOutPage from './DirectOutPage';

const STORE = { key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' };
const LOOKUP = {
  gangs: [
    {
      id: 'g1',
      number: '74',
      section_bn: 'লাকসাম',
      section_en: 'Laksam',
      km_from: '298.100',
      km_to: '301.900',
      members: [
        {
          id: 'e1',
          name_bn: 'আব্দুল করিম',
          name_en: 'Abdul Karim',
          mobile: '+8801730000228',
          designation_bn: 'মেট',
          designation_en: 'Mate',
        },
      ],
    },
  ],
  employees: [],
  work_types: [{ id: 'w1', code: 'ROUTINE', name_bn: 'নিয়মিত', name_en: 'Routine maintenance' }],
  approval: 'above_limit',
  in_charge: false,
  otp_required: true,
  late_reason_days: 3,
};
const ITEM = {
  id: 'i1',
  code: 'PW-ERC-1',
  name_bn: 'ইলাস্টিক রেল ক্লিপ',
  name_en: 'Elastic rail clip',
  uom: 'NOS',
  ft_in: false,
  stock: [{ pool: 'PET', grade: 'NEW', available: '1850.000000' }],
};

/** The server's answer to the limit check: one limit per issue for the receiver's post. */
const checkOf = (limit: string) =>
  http.post('*/api/v1/br/limits/check/', async ({ request }) => {
    const said = (await request.json()) as { lines: { item: string; pool: string; qty: string }[] };
    return HttpResponse.json(
      said.lines.map((l) => {
        const over = Number(l.qty) > Number(limit);
        return {
          item: l.item,
          pool: l.pool,
          qty: l.qty,
          asked: l.qty || '0',
          used: '0',
          left: limit,
          over,
          why: over ? ['issue'] : [],
          rule: {
            by: 'post',
            post: 'MATE',
            of: 'item',
            every_store: true,
            per_issue: limit,
            per_month: '4000.000',
          },
        };
      }),
    );
  });

interface Seen {
  created: unknown[];
  submitted: number;
  confirmed: unknown[];
}

function setup(
  over: Partial<typeof LOOKUP> = {},
  stage = 'READY',
  item: object = ITEM,
  open: object[] = [],
) {
  const seen: Seen = { created: [], submitted: 0, confirmed: [] };
  const doc = {
    id: 'd1',
    stage,
    office: STORE.key,
    challan_no: '',
    note: '',
    children: [],
    checks: [],
    lines: [],
  };
  server.use(
    http.get('*/api/v1/br/direct-out/stores/', () => HttpResponse.json([STORE])),
    http.get('*/api/v1/br/direct-out/lookup/', () => HttpResponse.json({ ...LOOKUP, ...over })),
    http.get('*/api/v1/br/direct-out/stock/', () => HttpResponse.json([item])),
    http.get('*/api/v1/br/direct-out/', () => HttpResponse.json({ results: open })),
    http.post('*/api/v1/br/direct-out/', async ({ request }) => {
      seen.created.push(await request.json());
      return HttpResponse.json(doc, { status: 201 });
    }),
    http.post('*/api/v1/br/direct-out/d1/submit/', () => {
      seen.submitted += 1;
      return HttpResponse.json(doc);
    }),
    http.post('*/api/v1/br/direct-out/d1/otp/', () =>
      HttpResponse.json({
        otp_required: true,
        late_reason_days: 3,
        challenges: {
          incharge: { challenge_id: 'c1', channel: 'email', masked_target: 'k***@example.test' },
        },
      }),
    ),
    http.post('*/api/v1/br/direct-out/d1/confirm/', async ({ request }) => {
      seen.confirmed.push(await request.json());
      return HttpResponse.json({ ...doc, stage: 'POSTED', challan_no: 'CH/2026/0001' });
    }),
  );
  server.use(checkOf('500'));
  renderApp(<DirectOutPage />);
  return seen;
}

async function choose(user: ReturnType<typeof userEvent.setup>, name: string, option: string) {
  await user.click(await screen.findByRole('combobox', { name }));
  await user.click(
    await screen.findByText(option, { selector: '.ant-select-item-option-content' }),
  );
}

async function fill(user: ReturnType<typeof userEvent.setup>, qty: string) {
  await choose(user, 'Gang', 'Gang 74 · Laksam');
  await choose(user, 'Person', 'Abdul Karim — Mate');
  await choose(user, 'Item', 'PW-ERC-1 · Elastic rail clip');
  await user.type(screen.getByLabelText('Quantity'), qty);
  await choose(user, 'Work type', 'Routine maintenance');
  await user.type(screen.getByLabelText(/Description/), ' on the up line');
}

beforeEach(async () => {
  localStorage.clear();
  await act(() => i18n.changeLanguage('en'));
});

describe('DirectOutPage', () => {
  it('shows the four steps and the live stock of the chosen item', async () => {
    const user = userEvent.setup();
    setup();
    expect(await screen.findByText('Who is receiving?')).toBeInTheDocument();
    for (const step of ['Receiver', 'Items & qty', 'Work details', 'Check & OTP']) {
      expect(screen.getAllByText(step).length).toBeGreaterThan(0);
    }
    await choose(user, 'Item', 'PW-ERC-1 · Elastic rail clip');
    expect(screen.getByTestId('avail-0')).toHaveTextContent('1,850 NOS');
  });

  it('numbers its steps in Bangla digits on the Bangla page (BUG-220)', async () => {
    await act(() => i18n.changeLanguage('bn'));
    setup();
    expect(await screen.findAllByText('৪')).toHaveLength(2); // the bar and the card
    expect(screen.queryByText('4')).not.toBeInTheDocument();
  });

  it('hands over an approved issue from the list, with the code', async () => {
    const user = userEvent.setup();
    const row = (id: string, stage: string) => ({
      id,
      stage,
      receiver_name_bn: 'করিম',
      receiver_name_en: 'Karim',
      created_at: '2026-12-25T02:00:00Z',
      items: [{ code: 'PW-1', name_bn: 'প্লেট', name_en: 'Plate', qty: '150.000000', uom: 'NOS' }],
    });
    const seen = setup({}, 'READY', ITEM, [row('d1', 'READY'), row('d2', 'WAITING_TIER')]);
    expect(await screen.findByText('Issues in progress')).toBeInTheDocument();
    expect(screen.getByText('Over the limit: waiting for approval')).toBeInTheDocument();
    const issue = screen.getAllByRole('button', { name: 'Issue with OTP' })[0]!; // only the approved one has it
    await user.click(issue);
    const dialog = await screen.findByRole('dialog');
    await user.type(within(dialog).getByRole('textbox'), '123456');
    await user.click(within(dialog).getByRole('button', { name: 'Confirm' }));
    expect(await screen.findByText('CH/2026/0001')).toBeInTheDocument();
    expect(seen.created).toHaveLength(0); // no new document is made
    expect(seen.confirmed).toHaveLength(1);
  });

  it('corrects a paper that was sent back and sends the same one again (BUG-210)', async () => {
    const user = userEvent.setup();
    const seen = setup({}, 'WAITING_TIER', { ...ITEM, stock: [] }, [
      {
        id: 'd1',
        stage: 'DRAFT',
        note: 'check the quantity',
        receiver_name_bn: 'করিম',
        receiver_name_en: 'Karim',
        created_at: '2026-12-25T02:00:00Z',
        items: [],
      },
    ]);
    const changed: unknown[] = [];
    server.use(
      http.get('*/api/v1/br/direct-out/d1/', () =>
        HttpResponse.json({
          id: 'd1',
          stage: 'DRAFT',
          office: STORE.key,
          note: 'check the quantity',
          receiver_kind: 'GANG_MEMBER',
          request_via: 'PHONE',
          employee: 'e1',
          gang: 'g1',
          work_type: 'ROUTINE',
          line_side: ['Up'],
          km_from: '10.500',
          km_to: null,
          work_desc_bn: 'রেল মেরামত',
          expects_recovery: false,
          expected_recovery_qty: null,
          lines: [
            {
              line_no: 1,
              item: 'i1',
              item_code: 'PW-ERC-1',
              item_name_bn: 'ক্লিপ',
              item_name_en: 'Elastic rail clip',
              pool: 'PET',
              grade: 'NEW',
              qty: '600.000000',
              uom: 'NOS',
            },
          ],
        }),
      ),
      http.patch('*/api/v1/br/direct-out/d1/', async ({ request }) => {
        changed.push(await request.json());
        return HttpResponse.json({ id: 'd1' });
      }),
    );
    expect(await screen.findByText('Reason: check the quantity')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Correct and send again' }));
    const qty = await screen.findByDisplayValue('600');
    expect(screen.getByTestId('avail-0')).toHaveTextContent('600 NOS'); // its own hold counts as free
    expect(screen.getByText('You are correcting a paper that was sent back.')).toBeInTheDocument();
    await user.clear(qty);
    await user.type(qty, '400');
    await user.click(screen.getByRole('button', { name: 'Issue with OTP' }));
    expect(await screen.findByText(/waiting for approval. You will be told/)).toBeInTheDocument();
    expect(changed[0]).toMatchObject({
      receiver: { kind: 'GANG_MEMBER', employee: 'e1' },
      work: { work_type: 'w1', km_from: '10.5', description: 'রেল মেরামত' },
      lines: [{ item: 'i1', pool: 'PET', grade: 'NEW', qty: '400' }],
    });
    expect(seen.created).toHaveLength(0);
    expect(seen.submitted).toBe(1);
  });

  it('takes the item that was searched for, not the one chosen before', async () => {
    const user = userEvent.setup();
    setup();
    const other = { ...ITEM, id: 'i2', code: 'PW-RAIL-9', name_en: 'Rail 90A' };
    await choose(user, 'Item', 'PW-ERC-1 · Elastic rail clip');
    server.use(
      http.get('*/api/v1/br/direct-out/stock/', ({ request }) =>
        HttpResponse.json(new URL(request.url).searchParams.get('q') === 'RAIL' ? [other] : []),
      ),
    );
    await user.click(screen.getByRole('combobox', { name: 'Item' }));
    await user.keyboard('RAIL');
    await screen.findByText('PW-RAIL-9 · Rail 90A', {
      selector: '.ant-select-item-option-content',
    });
    // the select reads the key code, which user-event leaves at 0
    fireEvent.keyDown(screen.getByRole('combobox', { name: 'Item' }), {
      key: 'Enter',
      keyCode: 13,
    });
    await waitFor(() =>
      expect(
        screen.getByRole('combobox', { name: 'Item' }).closest('.ant-select'),
      ).toHaveTextContent('PW-RAIL-9'),
    );
  });

  it('warns when the quantity is over the limit of the person and marks the line in the review', async () => {
    const user = userEvent.setup();
    setup();
    await choose(user, 'Gang', 'Gang 74 · Laksam');
    await choose(user, 'Person', 'Abdul Karim — Mate');
    await choose(user, 'Item', 'PW-ERC-1 · Elastic rail clip');
    await user.type(screen.getByLabelText('Quantity'), '800');
    expect(await screen.findByText('Above the limit.')).toBeInTheDocument();
    expect(screen.getByText(/limit 500 per issue, asked 800/)).toBeInTheDocument();
    expect(screen.getByText('Needs approval')).toBeInTheDocument();
  });

  it('asks nothing about limits while nobody is chosen', async () => {
    const user = userEvent.setup();
    setup();
    await choose(user, 'Item', 'PW-ERC-1 · Elastic rail clip');
    await user.type(screen.getByLabelText('Quantity'), '800');
    await new Promise((done) => setTimeout(done, 500)); // longer than the wait after the last key
    expect(screen.queryByText('Above the limit.')).not.toBeInTheDocument();
  });

  it('keeps the send button off until the steps are filled', async () => {
    setup();
    expect(await screen.findByRole('button', { name: 'Issue with OTP' })).toBeDisabled();
  });

  it('issues with the code and shows the challan number', async () => {
    const user = userEvent.setup();
    const seen = setup();
    await screen.findByText('Who is receiving?');
    await fill(user, '100');
    await user.click(screen.getByRole('button', { name: 'Issue with OTP' }));
    const box = await screen.findByLabelText('Code of the SSAE');
    await user.type(box, '123456');
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(await screen.findByTestId('challan-no')).toHaveTextContent('CH/2026/0001');
    expect(seen.created).toHaveLength(1);
    expect(seen.created[0]).toMatchObject({
      office: STORE.key,
      receiver: { kind: 'GANG_MEMBER', employee: 'e1' },
      lines: [{ item: 'i1', pool: 'PET', grade: 'NEW', qty: '100' }],
    });
    expect(seen.confirmed[0]).toEqual({
      codes: { incharge: { challenge_id: 'c1', code: '123456' } },
    });
  });

  it('sends every issue for approval when the setting says always, and asks for no code', async () => {
    const user = userEvent.setup();
    const seen = setup({ approval: 'always' }, 'WAITING_TIER');
    await screen.findByText('Who is receiving?');
    await fill(user, '100');
    await user.click(screen.getByRole('button', { name: 'Send for approval' }));
    expect(await screen.findByText(/waiting for approval. You will be told/)).toBeInTheDocument();
    expect(seen.submitted).toBe(1);
    expect(screen.queryByLabelText('Code of the SSAE')).not.toBeInTheDocument();
  });

  it.each([
    ['not made yet', 0],
    ['on its way', 1550],
  ])(
    'does not bring a sent issue back with a save that was %s',
    async (_, wait) => {
      const user = userEvent.setup();
      setup({ approval: 'always' }, 'WAITING_TIER');
      const calls: string[] = [];
      server.use(
        http.put('*/api/v1/br/form-drafts/*', async () => {
          await new Promise((r) => setTimeout(r, 700)); // a slow line
          calls.push('save');
          return HttpResponse.json({});
        }),
        http.delete('*/api/v1/br/form-drafts/*', () => {
          calls.push('delete');
          return new HttpResponse(null, { status: 204 });
        }),
      );
      await fill(user, '100');
      await new Promise((r) => setTimeout(r, wait));
      await user.click(screen.getByRole('button', { name: 'Send for approval' }));
      await screen.findByText(/waiting for approval. You will be told/);
      await new Promise((r) => setTimeout(r, 2400)); // longer than the delay of the save and the save itself
      expect(calls.at(-1)).toBe('delete');
    },
    15_000,
  );

  it('asks nobody about a line over the limit when the setting says never', async () => {
    const user = userEvent.setup();
    setup({ approval: 'never' });
    await fill(user, '800');
    expect(await screen.findByText('Above the limit.')).toBeInTheDocument();
    expect(screen.queryByText(/The line needs approval/)).not.toBeInTheDocument();
    expect(screen.getByText('Within limit')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Issue with OTP' })).toBeEnabled();
  });

  it('leaves the paper in the list when the code comes later, and gives it up only when told', async () => {
    const user = userEvent.setup();
    setup();
    let cancelled = 0;
    server.use(
      http.post('*/api/v1/br/direct-out/d1/cancel/', () => {
        cancelled += 1;
        return HttpResponse.json({});
      }),
    );
    await fill(user, '100');
    await user.click(screen.getByRole('button', { name: 'Issue with OTP' }));
    expect(await screen.findByText(/sent to the SSAE of the store/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Later' }));
    await waitFor(() => expect(screen.getByLabelText('Quantity')).toHaveValue('')); // a new form
    expect(cancelled).toBe(0);
    await fill(user, '50');
    // the name still holds the icon of the first press: jsdom ends no animation
    await user.click(screen.getByRole('button', { name: /Issue with OTP/ }));
    await user.click(await screen.findByRole('button', { name: 'Cancel this issue' }));
    await waitFor(() => expect(cancelled).toBe(1));
  });

  it('lets only the In-Charge say "not my instruction"', async () => {
    const user = userEvent.setup();
    const row = {
      id: 'd1',
      stage: 'READY',
      note: '',
      receiver_name_bn: 'করিম',
      receiver_name_en: 'Karim',
      created_at: '2026-12-25T02:00:00Z',
      items: [],
    };
    let denied = 0;
    const deny = http.post('*/api/v1/br/direct-out/d1/deny/', () => {
      denied += 1;
      return HttpResponse.json({});
    });
    setup({ in_charge: true }, 'READY', ITEM, [row]);
    server.use(deny);
    await user.click(await screen.findByRole('button', { name: 'Not my instruction' }));
    expect(denied).toBe(0); // it asks first
    await user.click(await screen.findByRole('button', { name: 'OK' }));
    await waitFor(() => expect(denied).toBe(1));
  });

  it('shows no "not my instruction" to the keeper', async () => {
    setup({}, 'READY', ITEM, [
      {
        id: 'd1',
        stage: 'READY',
        note: '',
        receiver_name_bn: 'করিম',
        receiver_name_en: 'Karim',
        created_at: '2026-12-25T02:00:00Z',
        items: [],
      },
    ]);
    expect(await screen.findByText('Ready, waiting for the code')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Not my instruction' })).not.toBeInTheDocument();
  });

  it('sends the day the material left the store', async () => {
    const user = userEvent.setup();
    const seen = setup();
    await fill(user, '100');
    fireEvent.change(screen.getByLabelText('Day the material left the store'), {
      target: { value: '2026-01-05' },
    });
    await user.type(screen.getByLabelText('Reason for the late entry'), 'The network was down');
    await user.click(screen.getByRole('button', { name: 'Issue with OTP' }));
    await waitFor(() =>
      expect(seen.created[0]).toMatchObject({
        real_date: '2026-01-05',
        late_reason: 'The network was down',
      }),
    );
  });

  it('keeps the form in the browser as the keeper types', async () => {
    const user = userEvent.setup();
    setup();
    await screen.findByText('Who is receiving?');
    await user.type(screen.getByLabelText(/Description/), 'abc');
    await waitFor(() =>
      expect(localStorage.getItem('br-direct-out-draft:SSAE/WAY-CML')).toContain('abc'),
    );
  });

  it('shows a wrong code inside the code box and posts nothing', async () => {
    const user = userEvent.setup();
    setup();
    server.use(
      http.post('*/api/v1/br/direct-out/d1/confirm/', () =>
        HttpResponse.json(
          {
            error: {
              code: 'validation_error',
              message: 'The code is wrong.',
              message_en: 'The code is wrong.',
            },
          },
          { status: 400 },
        ),
      ),
    );
    await screen.findByText('Who is receiving?');
    await fill(user, '100');
    await user.click(screen.getByRole('button', { name: 'Issue with OTP' }));
    await user.type(await screen.findByLabelText('Code of the SSAE'), '000000');
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('The code is wrong.');
    expect(screen.queryByTestId('challan-no')).not.toBeInTheDocument();
  });
});
