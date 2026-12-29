import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { meFixture, perm, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import ReceiptsPage from './ReceiptsPage';
import ReturnsPage from './ReturnsPage';

const page = (results: unknown[]) =>
  HttpResponse.json({ count: results.length, next: null, previous: null, results });
const line = {
  item: 'i1',
  item_code: 'PW-1',
  item_name_bn: 'ফিস প্লেট',
  item_name_en: 'Fish plate',
  uom: 'NOS',
  pool: 'IMP',
  grade: 'NEW',
  qty: '50.000',
  to_pool: '',
  to_grade: '',
};
const row = {
  lines: [line],
  photos: 0,
  office: 'SSAE/WAY-CML',
  created_at: '2026-12-28T00:00:00Z',
  reversal: null,
};

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
  serveMe(meFixture({ permissions: [perm('br.reversal.ask')] }));
  server.use(
    http.get('*/api/v1/br/direct-out/stores/', () =>
      HttpResponse.json([{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }]),
    ),
    http.get('*/api/v1/br/requisitions/', () => page([])),
    http.get('*/api/v1/br/returns/', () => page([])),
    http.get('*/api/v1/br/stock-in/items/', () =>
      HttpResponse.json([
        {
          id: 'i1',
          code: 'PW-1',
          name_bn: 'ফিস প্লেট',
          name_en: 'Fish plate',
          uom: 'NOS',
          ft_in: false,
        },
      ]),
    ),
  );
});

describe('Reversal', () => {
  it('asks for the reversal of a posted receipt, with a reason', async () => {
    const user = userEvent.setup();
    let body: unknown;
    const receipt = {
      id: 'r1',
      stage: 'POSTED',
      kind: 'DIRECT',
      office: 'SSAE/WAY-CML',
      number: 'GR/12',
      received_on: '2026-12-28',
      late_remark: { bn: '', en: '' },
      from_whom: 'Supplier',
      voucher_no: '',
      note: '',
    };
    server.use(
      http.get('*/api/v1/br/stock-in/stores/', () => HttpResponse.json([])),
      http.get('*/api/v1/br/stock-in/', () =>
        page([
          { ...receipt, reversal: null },
          {
            ...receipt,
            id: 'r2',
            number: 'GR/13',
            stage: 'REVERSED',
            reversal: { stage: 'DONE', number: 'RV/1', reason: 'x' },
          },
        ]),
      ),
      http.post('*/api/v1/br/reversals/', async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ id: 'v1' }, { status: 201 });
      }),
    );
    renderApp(<ReceiptsPage />);
    expect(await screen.findByText('Reversed by RV/1')).toBeInTheDocument();
    await user.click(await screen.findByRole('button', { name: 'Ask for reversal GR/12' }));
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByRole('button', { name: 'Send' })).toBeDisabled();
    await user.type(within(dialog).getByLabelText('Why is it wrong?'), 'wrong quantity');
    await user.click(within(dialog).getByRole('button', { name: 'Send' }));
    await waitFor(() =>
      expect(body).toEqual({ kind: 'stock_in', paper: 'r1', reason: 'wrong quantity' }),
    );
  });

  it('lets the writer correct a request that was sent back', async () => {
    const user = userEvent.setup();
    let body: unknown;
    const asked = {
      id: 'v1',
      kind: 'damage',
      paper_id: 'd1',
      number: 'ADJ/1',
      office: 'SSAE/WAY-CML',
      reason: 'wrong',
      stage: 'SENT_BACK',
      note: 'which one?',
      reversal_number: '',
      asked_by: 'Keeper',
      is_writer: true,
      created_at: '2026-12-28T00:00:00Z',
    };
    server.use(
      http.get('*/api/v1/br/reversals/', () =>
        page([asked, { ...asked, id: 'v2', number: 'ADJ/2', is_writer: false }]),
      ),
      http.post('*/api/v1/br/reversals/v1/submit/', async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(asked);
      }),
    );
    renderApp(<ReturnsPage />, '/?tab=reversal');
    expect((await screen.findAllByText('Answer: which one?')).length).toBe(2);
    expect(screen.getAllByRole('button', { name: 'Send again' })).toHaveLength(1);
    await user.type(screen.getByLabelText('Why is it wrong? ADJ/1'), ' item');
    await user.click(screen.getByRole('button', { name: 'Send again' }));
    await waitFor(() => expect(body).toEqual({ reason: 'wrong item' }));
  });

  it('corrects a damage report that was sent back', async () => {
    const user = userEvent.setup();
    let body: unknown;
    server.use(
      http.get('*/api/v1/br/damage/', () =>
        page([
          {
            ...row,
            id: 'd1',
            stage: 'SENT_BACK',
            reason: 'broken',
            note: 'only 20',
            mine: true,
          },
        ]),
      ),
      http.post('*/api/v1/br/damage/d1/submit/', async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ ...row, id: 'd2', stage: 'WAITING' });
      }),
    );
    renderApp(<ReturnsPage />, '/?tab=damage');
    expect(await screen.findByText('Answer: only 20')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Correct' }));
    const qty = screen
      .getAllByLabelText('Quantity')
      .find((x) => (x as HTMLInputElement).value === '50') as HTMLElement;
    expect(qty).toHaveValue('50');
    await user.clear(qty);
    await user.type(qty, '20');
    await user.click(screen.getByRole('button', { name: 'Send again' }));
    await waitFor(() =>
      expect(body).toMatchObject({
        lines: [{ item: 'i1', qty: '20', pool: 'IMP' }],
        reason: 'broken',
      }),
    );
  });

  it('corrects a category move that was sent back', async () => {
    const user = userEvent.setup();
    let body: unknown;
    server.use(
      http.get('*/api/v1/br/pool-moves/', () =>
        page([
          {
            ...row,
            id: 'm1',
            stage: 'SENT_BACK',
            reason: 'moved',
            note: 'not SAR',
            mine: true,
            lines: [{ ...line, to_pool: 'CON', to_grade: 'SH' }],
          },
        ]),
      ),
      http.post('*/api/v1/br/pool-moves/m1/submit/', async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ ...row, id: 'm1', stage: 'WAITING_INCHARGE' });
      }),
    );
    renderApp(<ReturnsPage />, '/?tab=move');
    await user.click(await screen.findByRole('button', { name: 'Correct' }));
    await user.click(screen.getByRole('button', { name: 'Send again' }));
    await waitFor(() =>
      expect(body).toMatchObject({
        lines: [{ from_pool: 'IMP', to_pool: 'CON', to_grade: 'SH', qty: '50' }],
      }),
    );
  });
});
