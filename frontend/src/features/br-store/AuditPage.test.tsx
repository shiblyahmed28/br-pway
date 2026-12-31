import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import AuditPage from './AuditPage';

const head = {
  id: 'a1',
  ref_no: 'PV-1',
  office: 'SSAE/WAY-CML',
  pool: '',
  team: '',
  stage: 'COUNTING',
  started_at: '2026-12-22T00:00:00Z',
  submitted_at: null,
  note: '',
  lines_count: 1,
  difference_count: 0,
  adjusted: false,
  released: [] as unknown[],
};
const sheet = {
  ...head,
  moved_count: 1,
  lines: [
    {
      id: 'l1',
      item: 'i1',
      item_code: 'PW-1',
      item_name_bn: 'ফিস প্লেট',
      item_name_en: 'Fish plate',
      pool: 'IMP',
      grade: 'NEW',
      system: '1000.000',
      counted: null,
      difference: null,
      reason: '',
      moved: true,
      current: '1050.000',
    },
  ],
};

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('AuditPage', () => {
  it('names the papers that lost the stock held for them', async () => {
    const user = userEvent.setup();
    const done = {
      ...sheet,
      stage: 'POSTED',
      released: [
        { type: 'workflow.requisition', id: 'r1', number: 'REQ-7', item_code: 'PW-1' },
        { type: 'br.pool_move', id: 'm1', number: '', item_code: 'PW-1' },
      ],
    };
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () =>
        HttpResponse.json([{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }]),
      ),
      http.get('*/api/v1/br/audits/', () =>
        HttpResponse.json({ count: 1, next: null, previous: null, results: [done] }),
      ),
      http.get('*/api/v1/br/audits/a1/', () => HttpResponse.json(done)),
    );
    renderApp(<AuditPage />);
    await user.click(await screen.findByRole('button', { name: 'Open' }));
    expect(await screen.findByText('PW-1 · Requisition REQ-7')).toBeInTheDocument();
    expect(screen.getByText('PW-1 · Category move or other paper')).toBeInTheDocument();
  });

  it('counts the store that was chosen, for a person who has more than one', async () => {
    const user = userEvent.setup();
    let started: unknown;
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () =>
        HttpResponse.json([
          { key: 'SSAE/WAY-AKA', name_bn: 'আখাউড়া', name_en: 'Akhaura' },
          { key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' },
        ]),
      ),
      http.get('*/api/v1/br/audits/', () =>
        HttpResponse.json({ count: 0, next: null, previous: null, results: [] }),
      ),
      http.get('*/api/v1/br/audits/a1/', () => HttpResponse.json(sheet)),
      http.post('*/api/v1/br/audits/', async ({ request }) => {
        started = await request.json();
        return HttpResponse.json(sheet, { status: 201 });
      }),
    );
    renderApp(<AuditPage />);
    await user.click(await screen.findByRole('combobox', { name: 'Store' }));
    await user.click(
      await screen.findByText('Cumilla', { selector: '.ant-select-item-option-content' }),
    );
    await user.click(screen.getByRole('button', { name: 'Start count' }));
    await vi.waitFor(() => expect(started).toMatchObject({ office: 'SSAE/WAY-CML' }));
  });

  it('shows the frozen quantity with the moved warning and sends the counted quantity and reason', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () =>
        HttpResponse.json([{ key: 'SSAE/WAY-CML', name_bn: 'কুমিল্লা', name_en: 'Cumilla' }]),
      ),
      http.get('*/api/v1/br/audits/', () =>
        HttpResponse.json({ count: 1, next: null, previous: null, results: [head] }),
      ),
      http.get('*/api/v1/br/audits/a1/', () => HttpResponse.json(sheet)),
      http.post('*/api/v1/br/audits/a1/counts/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json(sheet);
      }),
    );
    renderApp(<AuditPage />);
    await user.click(await screen.findByRole('button', { name: 'Open' }));
    expect(
      await screen.findByText(/Stock moved since the count started: now 1,?050/),
    ).toBeInTheDocument();
    await user.type(screen.getByLabelText('Counted PW-1 NEW'), '990');
    await user.type(screen.getByLabelText('Reason PW-1 NEW'), 'worn');
    await user.click(screen.getByRole('button', { name: 'Save counts' }));
    await screen.findByText('Counts saved.');
    expect(seen[0]).toEqual({ lines: [{ line: 'l1', counted: '990', reason: 'worn' }] });
  });

  it('adds found stock that is not on the sheet, together with the counts typed so far', async () => {
    const user = userEvent.setup();
    const seen: unknown[] = [];
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () => HttpResponse.json([])),
      http.get('*/api/v1/br/audits/', () =>
        HttpResponse.json({ count: 1, next: null, previous: null, results: [head] }),
      ),
      http.get('*/api/v1/br/audits/a1/', () => HttpResponse.json(sheet)),
      http.get('*/api/v1/br/stock-in/items/', () =>
        HttpResponse.json([{ id: 'i9', code: 'PW-9', name_bn: 'রেল', name_en: 'Rail' }]),
      ),
      http.post('*/api/v1/br/audits/a1/counts/', async ({ request }) => {
        seen.push(await request.json());
        return HttpResponse.json(sheet);
      }),
    );
    renderApp(<AuditPage />);
    await user.click(await screen.findByRole('button', { name: 'Open' }));
    await user.type(await screen.findByLabelText('Counted PW-1 NEW'), '1000');
    expect(screen.getByRole('button', { name: 'Add to the count' })).toBeDisabled();
    await user.click(screen.getByLabelText('Found item'));
    await user.click(await screen.findByText('PW-9 · Rail'));
    await user.type(screen.getByLabelText('Found quantity'), '3');
    await user.type(screen.getByLabelText('Found reason'), 'behind the shed');
    await user.click(screen.getByRole('button', { name: 'Add to the count' }));
    await screen.findByText('Counts saved.');
    expect(seen[0]).toEqual({
      lines: [
        { line: 'l1', counted: '1000', reason: '' },
        { item: 'i9', pool: 'IMP', grade: 'NEW', counted: '3', reason: 'behind the shed' },
      ],
    });
  });

  it('works out the difference from Bangla digits and shows every number in Bangla (BUG-220, BUG-221)', async () => {
    await act(() => i18n.changeLanguage('bn'));
    const user = userEvent.setup();
    const closed = {
      ...sheet,
      id: 'a2',
      ref_no: 'PV-2',
      stage: 'WAITING',
      lines: [
        { ...sheet.lines[0], id: 'l2', counted: '10.000', difference: '-990.000', reason: 'কম' },
      ],
    };
    server.use(
      http.get('*/api/v1/br/direct-out/stores/', () => HttpResponse.json([])),
      http.get('*/api/v1/br/audits/', () =>
        HttpResponse.json({ count: 2, next: null, previous: null, results: [head, closed] }),
      ),
      http.get('*/api/v1/br/audits/a1/', () => HttpResponse.json(sheet)),
      http.get('*/api/v1/br/audits/a2/', () => HttpResponse.json(closed)),
    );
    renderApp(<AuditPage />);
    const [first, second] = await screen.findAllByRole('button', { name: 'খুলুন' });
    await user.click(first!);
    await user.type(await screen.findByLabelText('গুনে পাওয়া PW-1 NEW'), '৯৯০');
    expect(screen.getByText('-১০')).toBeInTheDocument();
    await user.click(second!);
    expect(await screen.findByRole('heading', { name: 'PV-২' })).toBeInTheDocument();
    expect(screen.getByLabelText('গুনে পাওয়া PW-1 NEW')).toHaveValue('১০');
  });
});
