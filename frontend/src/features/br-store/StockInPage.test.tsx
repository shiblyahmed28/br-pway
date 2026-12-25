import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import StockInPage from './StockInPage';

const STORE = { key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' };
const ITEM = {
  id: 'i1',
  code: 'PW-ERC-1',
  name_bn: 'ইলাস্টিক রেল ক্লিপ',
  name_en: 'Elastic rail clip',
  uom: 'NOS',
  ft_in: false,
};

function setup(rateRequired = true) {
  const seen: { created: unknown[]; submitted: number } = { created: [], submitted: 0 };
  const doc = { id: 'd1', stage: 'POSTED', kind: 'DIRECT', number: 'SI/2026/0001' };
  server.use(
    http.get('*/api/v1/br/stock-in/stores/', () => HttpResponse.json([STORE])),
    http.get('*/api/v1/br/stock-in/lookup/', () =>
      HttpResponse.json({
        batches: [],
        issues: [],
        rate_required: rateRequired,
        needs_incharge: false,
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
  renderApp(<StockInPage />);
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

  it('asks for the rate while the setting is on and sends a direct receipt', async () => {
    const user = userEvent.setup();
    const seen = setup();
    await pickItem(user);
    await user.type(screen.getByLabelText('Qty'), '10');
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    expect(seen.created).toHaveLength(0); // no rate: nothing is sent
    await user.type(screen.getByLabelText(/Unit rate/), '25');
    await user.click(screen.getByRole('button', { name: 'Submit' }));
    expect(await screen.findByTestId('receipt-no')).toHaveTextContent('SI/2026/0001');
    expect(seen.created[0]).toMatchObject({
      kind: 'DIRECT',
      office: STORE.key,
      lines: [{ item: 'i1', pool: 'IMP', grade: 'NEW', qty: '10', rate: '25' }],
    });
    expect(seen.submitted).toBe(1);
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
