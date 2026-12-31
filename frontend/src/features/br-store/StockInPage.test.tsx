import { act, fireEvent, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { todayInDhaka } from '@/features/br-common/date';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import StockInPage from './StockInPage';

const STORE = { key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' };
const PAPER = () => new File(['%PDF'], 'challan.pdf', { type: 'application/pdf' });
const ITEM = {
  id: 'i1',
  code: 'PW-ERC-1',
  name_bn: 'ইলাস্টিক রেল ক্লিপ',
  name_en: 'Elastic rail clip',
  uom: 'NOS',
  ft_in: false,
};

function setup(rateRequired = true, route = '/br/in') {
  const seen: { created: unknown[]; submitted: number; papers: number } = {
    created: [],
    submitted: 0,
    papers: 0,
  };
  const doc = { id: 'd1', stage: 'POSTED', kind: 'DIRECT', number: 'SI/2026/0001' };
  server.use(
    http.get('*/api/v1/br/stock-in/stores/', () => HttpResponse.json([STORE])),
    http.get('*/api/v1/br/stock-in/lookup/', () =>
      HttpResponse.json({
        batches: [],
        issues: [],
        rate_kinds: rateRequired ? ['AGAINST_PR', 'CONTRACT', 'DIRECT'] : [],
        paper_kinds: ['AGAINST_PR', 'PROJECT', 'CONTRACT', 'SECTION_REHAB', 'DIRECT'],
        approvers: {
          AGAINST_PR: ['incharge', 'subdiv'],
          PROJECT: ['incharge', 'subdiv'],
          CONTRACT: ['incharge', 'subdiv'],
          SECTION_REHAB: ['incharge', 'subdiv'],
          RECOVERED: ['incharge', 'subdiv'],
          DIRECT: ['subdiv'],
        },
        late_reason_days: 3,
      }),
    ),
    http.get('*/api/v1/br/stock-in/items/', () => HttpResponse.json([ITEM])),
    http.post('*/api/v1/br/stock-in/', async ({ request }) => {
      seen.created.push(await request.json());
      return HttpResponse.json(doc, { status: 201 });
    }),
    http.post('*/api/v1/br/stock-in/d1/submit/', () => {
      seen.submitted += 1;
      return HttpResponse.json(doc);
    }),
  );
  // the FormData of jsdom does not get through the mock server, so the upload is answered here
  const real = globalThis.fetch;
  vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
    if (!(init?.body instanceof FormData)) return real(input, init);
    seen.papers += 1;
    return Promise.resolve(Response.json({ id: 'a1' }, { status: 201 }));
  });
  renderApp(<StockInPage />, route);
  return seen;
}

async function pickItem(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole('combobox', { name: 'Item' }));
  await user.click(
    await screen.findByText('PW-ERC-1 · Elastic rail clip', {
      selector: '.ant-select-item-option-content',
    }),
  );
}

afterEach(() => vi.restoreAllMocks());

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('StockInPage', () => {
  it('shows the six sources and works the value of a line from quantity and rate', async () => {
    const user = userEvent.setup();
    setup();
    expect(await screen.findByRole('radio', { name: /Direct stock in/ })).toBeChecked();
    for (const name of [/Against purchase requisition/, /From a project/, /Recovered after work/]) {
      expect(screen.getByRole('radio', { name: name })).toBeInTheDocument();
    }
    await pickItem(user);
    await user.type(screen.getByLabelText('Qty'), '120');
    await user.type(screen.getByLabelText(/Unit rate/), '2100');
    expect(screen.getByTestId('in-value-0')).toHaveTextContent('2,52,000.00');
    expect(screen.getByTestId('in-total')).toHaveTextContent('2,52,000.00');
  });

  it('works out the value from Bangla digits too (BUG-221)', async () => {
    const user = userEvent.setup();
    setup();
    await screen.findByRole('radio', { name: /Direct stock in/ });
    await pickItem(user);
    await user.type(screen.getByLabelText('Qty'), '১২০');
    await user.type(screen.getByLabelText(/Unit rate/), '২১০০');
    expect(screen.getByTestId('in-value-0')).toHaveTextContent('2,52,000.00');
  });

  it('corrects a receipt that was sent back and sends the same one again (BUG-210)', async () => {
    const user = userEvent.setup();
    const changed: unknown[] = [];
    server.use(
      http.get('*/api/v1/br/stock-in/d1/', () =>
        HttpResponse.json({
          id: 'd1',
          stage: changed.length ? 'WAITING_INCHARGE' : 'DRAFT', // it is read again after the send
          kind: 'PROJECT',
          office: STORE.key,
          number: '',
          note: 'wrong rate',
          received_on: '2026-12-20',
          late_reason: 'The papers came late',
          from_whom: 'Supplier',
          voucher_no: 'V-9',
          pr_ref: '',
          source: { id: 'b1', title_bn: 'প্রকল্প' },
          issue: null,
          lines: [
            {
              line_no: 1,
              item: 'i1',
              item_code: 'PW-ERC-1',
              item_name_bn: 'ক্লিপ',
              item_name_en: 'Elastic rail clip',
              pool: 'SAR',
              grade: 'NEW',
              qty: '10.000000',
              uom: 'NOS',
              rate: '25.000000',
            },
          ],
          attachments: [{ id: 'a1', name: 'challan.pdf', size: 10 }],
        }),
      ),
      http.patch('*/api/v1/br/stock-in/d1/', async ({ request }) => {
        changed.push(await request.json());
        return HttpResponse.json({ id: 'd1' });
      }),
    );
    const seen = setup(true, '/br/in?paper=d1');
    expect(await screen.findByText('Reason: wrong rate')).toBeInTheDocument();
    const rate = await screen.findByDisplayValue('25');
    await user.clear(rate);
    await user.type(rate, '30');
    await user.click(screen.getByRole('button', { name: 'Submit' })); // the paper it has is enough
    expect(await screen.findByTestId('receipt-no')).toBeInTheDocument();
    await new Promise((r) => setTimeout(r, 300));
    expect(screen.getByTestId('receipt-no')).toBeInTheDocument(); // and the answer stays on the page
    expect(changed[0]).toMatchObject({
      header: { voucher_no: 'V-9', late_reason: 'The papers came late', source: { id: 'b1' } },
      lines: [{ item: 'i1', pool: 'SAR', qty: '10', rate: '30' }],
    });
    expect(seen.created).toHaveLength(0);
    expect(seen.submitted).toBe(1);
  });

  it('asks for the rate while the setting is on and sends a direct receipt', async () => {
    const user = userEvent.setup();
    const seen = setup();
    await pickItem(user);
    await user.type(screen.getByLabelText('Qty'), '10');
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    expect(seen.created).toHaveLength(0); // no rate: nothing is sent
    await user.type(screen.getByLabelText(/Unit rate/), '25');
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    expect(await screen.findByText('Attach at least one paper.')).toBeInTheDocument(); // CO-214
    expect(seen.created).toHaveLength(0);
    await user.upload(screen.getByLabelText('Challan / voucher'), PAPER());
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    expect(await screen.findByTestId('receipt-no')).toHaveTextContent('SI/2026/0001');
    expect(seen.papers).toBe(1);
    expect(seen.created[0]).toMatchObject({
      kind: 'DIRECT',
      office: STORE.key,
      lines: [{ item: 'i1', pool: 'IMP', grade: 'NEW', qty: '10', rate: '25' }],
    });
    expect(seen.submitted).toBe(1);
  });

  it('asks why when the day lies more than three days back', async () => {
    const user = userEvent.setup();
    const seen = setup();
    await pickItem(user);
    await user.type(screen.getByLabelText('Qty'), '10');
    await user.type(screen.getByLabelText(/Unit rate/), '25');
    await user.upload(screen.getByLabelText('Challan / voucher'), PAPER());
    const day = screen.getByLabelText('Received on');
    const back = (days: number) => todayInDhaka(new Date(Date.now() - days * 86_400_000));
    fireEvent.change(day, { target: { value: back(3) } });
    expect(screen.queryByLabelText('Reason for the late entry')).not.toBeInTheDocument();
    fireEvent.change(day, { target: { value: back(4) } });
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    expect(await screen.findByText('Say why this is entered late.')).toBeInTheDocument();
    expect(seen.created).toHaveLength(0);
    await user.type(screen.getByLabelText('Reason for the late entry'), 'The papers came late');
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    expect(await screen.findByTestId('receipt-no')).toBeInTheDocument();
    expect(seen.created[0]).toMatchObject({
      header: { received_on: back(4), late_reason: 'The papers came late' },
    });
  });

  it('says who approves each kind, and needs a rate only for what was bought', async () => {
    const user = userEvent.setup();
    setup();
    expect(await screen.findByText(/This goes to the AEN\/SAEN for approval/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Unit rate/).closest('label')).toHaveTextContent('*');
    await user.click(screen.getByRole('radio', { name: /Recovered after work/ }));
    expect(screen.getByText(/The SSAE checks this, then the AEN\/SAEN/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Unit rate/).closest('label')).not.toHaveTextContent('*');
    expect(screen.queryByText(/Attach at least one paper/)).not.toBeInTheDocument();
  });

  it('puts project receipts in S A Return stock and needs the papers', async () => {
    const user = userEvent.setup();
    const seen = setup(false);
    await user.click(await screen.findByRole('radio', { name: /From a project/ }));
    await user.type(screen.getByLabelText('Name of project, contract or section'), 'Dual gauge');
    await pickItem(user);
    await user.type(screen.getByLabelText('Qty'), '5');
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    expect(seen.created).toHaveLength(0); // the papers are missing
    expect(screen.getByRole('combobox', { name: 'Category' })).toBeDisabled();
  });
});
