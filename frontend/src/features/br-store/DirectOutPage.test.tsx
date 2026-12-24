import { act, screen, waitFor } from '@testing-library/react';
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
  needs_incharge: false,
  otp_required: true,
};
const ITEM = {
  id: 'i1',
  code: 'PW-ERC-1',
  name_bn: 'ইলাস্টিক রেল ক্লিপ',
  name_en: 'Elastic rail clip',
  uom: 'NOS',
  ft_in: false,
  stock: [{ pool: 'PET', grade: 'NEW', available: '1850.000000' }],
  limits: [{ pool: 'PET', per_issue_qty: '500.000', per_month_qty: '4000.000', used_qty: '0' }],
};

interface Seen {
  created: unknown[];
  submitted: number;
  confirmed: unknown[];
}

function setup(over: Partial<typeof LOOKUP> = {}, stage = 'READY', item: object = ITEM) {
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
        challenges: {
          issuer: { challenge_id: 'c1', channel: 'email', masked_target: 'k***@example.test' },
        },
      }),
    ),
    http.post('*/api/v1/br/direct-out/d1/confirm/', async ({ request }) => {
      seen.confirmed.push(await request.json());
      return HttpResponse.json({ ...doc, stage: 'POSTED', challan_no: 'CH/2026/0001' });
    }),
  );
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
    expect(screen.getByTestId('avail-0')).toHaveTextContent('1850 NOS');
  });

  it('warns when the quantity is over the limit and marks the line in the review', async () => {
    const user = userEvent.setup();
    setup();
    await choose(user, 'Item', 'PW-ERC-1 · Elastic rail clip');
    await user.type(screen.getByLabelText('Quantity'), '800');
    expect(await screen.findByText('Issue limit exceeded.')).toBeInTheDocument();
    expect(screen.getByText('Needs approval')).toBeInTheDocument();
  });

  it('says the cost is not known when a value limit cannot be checked', async () => {
    const user = userEvent.setup();
    const limits = [{ ...ITEM.limits[0], cost_unknown_grades: ['NEW'] }];
    setup({}, 'READY', { ...ITEM, limits });
    await choose(user, 'Item', 'PW-ERC-1 · Elastic rail clip');
    await user.type(screen.getByLabelText('Quantity'), '5');
    expect(await screen.findByText(/the cost is not known/)).toBeInTheDocument();
    expect(screen.queryByText('Issue limit exceeded.')).not.toBeInTheDocument();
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
    const box = await screen.findByLabelText("Issuer's code");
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
      codes: { issuer: { challenge_id: 'c1', code: '123456' } },
    });
  });

  it('shows "Send for approval" when the Store In-Charge approves first, and no code step', async () => {
    const user = userEvent.setup();
    const seen = setup({ needs_incharge: true }, 'WAITING_INCHARGE');
    await screen.findByText('Who is receiving?');
    await fill(user, '100');
    await user.click(screen.getByRole('button', { name: 'Send for approval' }));
    expect(await screen.findByText(/Waiting for the Store In-Charge/)).toBeInTheDocument();
    expect(seen.submitted).toBe(1);
    expect(screen.queryByLabelText("Issuer's code")).not.toBeInTheDocument();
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
    await user.type(await screen.findByLabelText("Issuer's code"), '000000');
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('The code is wrong.');
    expect(screen.queryByTestId('challan-no')).not.toBeInTheDocument();
  });
});
