import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import CleanupPage from './CleanupPage';

const REPORT = {
  raw_rows: 526,
  groups: 2,
  new_items: 1,
  merged: 1,
  skipped: 0,
  flagged_rows: 3,
  flagged_groups: 1,
};
const GROUPS = [
  {
    id: 'g1',
    key: 'ফিস প্লেট ৭৫ পাঃ এ',
    name_bn: 'ফিস প্লেট ৭৫ পাঃ এ',
    name_en: '',
    group_code: 'FISH',
    pool_codes: ['IMP', 'PET'],
    unit_code: 'NOS',
    gauge: 'NA',
    rail_section: '75A',
    decision: 'NEW',
    merge_item: null,
    merge_item_code: null,
    item_code: null,
    flagged: true,
    flag_reasons: ['null_condition'],
    similar: ['ফিস প্লেট ৭৫ পাঃ এ (জগল)'],
    variants: [
      {
        line: '5',
        raw_name: 'ফিস প্লেট ৭৫ পাঃ -এ',
        pool: 'IMP',
        grade: 'NEW',
        condition: '(New)',
        flag: '',
      },
      {
        line: '9',
        raw_name: 'ফিসপ্লেট ৭৫ পাঃ এ',
        pool: 'PET',
        grade: 'NEW',
        condition: '[NULL]',
        flag: 'null_condition',
      },
    ],
  },
  {
    id: 'g2',
    key: 'রেল ৯০ পাঃ এ',
    name_bn: 'রেল ৯০ পাঃ এ',
    name_en: '',
    group_code: 'RAIL',
    pool_codes: ['SAR'],
    unit_code: 'FT',
    gauge: 'NA',
    rail_section: '90A',
    decision: 'MERGE',
    merge_item: 'i1',
    merge_item_code: 'PW-RAIL-00001',
    item_code: null,
    flagged: false,
    flag_reasons: [],
    variants: [],
  },
];
const BATCH = {
  id: 'b1',
  source_name: 'items-526-raw.tsv',
  status: 'DRAFT',
  raw_rows: 526,
  created_at: '2026-12-22T10:00:00Z',
  approved_at: null,
  report: REPORT,
};

function setup(status = 'DRAFT') {
  const calls = { patch: [] as unknown[], approve: 0, query: [] as string[] };
  server.use(
    http.get('*/api/v1/br/item-cleanup/', () => HttpResponse.json([{ ...BATCH, status }])),
    http.get('*/api/v1/br/item-cleanup/b1/', ({ request }) => {
      calls.query.push(new URL(request.url).search);
      return HttpResponse.json({ ...BATCH, status, groups: GROUPS });
    }),
    http.patch('*/api/v1/br/item-cleanup/b1/groups/:id/', async ({ request }) => {
      calls.patch.push(await request.json());
      return HttpResponse.json(GROUPS[0]);
    }),
    http.post('*/api/v1/br/item-cleanup/b1/approve/', () => {
      calls.approve += 1;
      return HttpResponse.json({ ...BATCH, status: 'APPROVED' });
    }),
  );
  renderApp(<CleanupPage />);
  return calls;
}

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('CleanupPage', () => {
  it('shows the report, the groups with their flags and the raw spellings', async () => {
    setup();
    expect(await screen.findByText('526')).toBeInTheDocument();
    expect(screen.getByText('Raw rows')).toBeInTheDocument();
    expect(await screen.findByDisplayValue('ফিস প্লেট ৭৫ পাঃ এ')).toBeInTheDocument();
    expect(screen.getByText('Condition missing: taken as New')).toBeInTheDocument();
    expect(screen.getByText('Merge into PW-RAIL-00001')).toBeInTheDocument();
    expect(screen.getByText('Looks like: ফিস প্লেট ৭৫ পাঃ এ (জগল)')).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole('button', { name: /expand row/i })[0]!);
    expect(await screen.findByText('ফিস প্লেট ৭৫ পাঃ -এ')).toBeInTheDocument();
    expect(screen.getByText('ফিসপ্লেট ৭৫ পাঃ এ')).toBeInTheDocument();
  });

  it('saves an edited name and a changed decision', async () => {
    const calls = setup();
    const box = await screen.findByDisplayValue('ফিস প্লেট ৭৫ পাঃ এ');
    await userEvent.clear(box);
    await userEvent.type(box, 'ফিস প্লেট ৭৫ পাঃ এ (বড়)');
    await userEvent.tab();
    await waitFor(() => expect(calls.patch).toContainEqual({ name_bn: 'ফিস প্লেট ৭৫ পাঃ এ (বড়)' }));
  });

  it('lets the item group be changed while the batch is a draft', async () => {
    const calls = setup();
    await userEvent.click(await screen.findByLabelText('Item group ফিস প্লেট ৭৫ পাঃ এ'));
    await userEvent.click(await screen.findByTitle('Fastenings'));
    await waitFor(() => expect(calls.patch).toContainEqual({ group_code: 'FAST' }));
  });

  it('merges a group into any item picked from the item master (D-BR-074)', async () => {
    server.use(
      http.get('*/api/v1/br/items/', () =>
        HttpResponse.json({
          count: 1,
          next: null,
          previous: null,
          results: [
            {
              id: 'it9',
              code: 'PW-RAIL-00009',
              name_bn: 'বল্টু',
              name_en: 'Bolt',
              unit: 'NOS',
              pools: [],
              gauge: 'NA',
              rail_section: '',
            },
          ],
        }),
      ),
    );
    const calls = setup();
    await userEvent.click(
      await screen.findByLabelText(/Merge into another item… ফিস প্লেট ৭৫ পাঃ এ/),
    );
    await userEvent.click(await screen.findByTitle('PW-RAIL-00009 · Bolt'));
    await waitFor(() =>
      expect(calls.patch).toContainEqual({ merge_item: 'it9', decision: 'MERGE' }),
    );
  });

  it('sends the flagged filter and the search to the server', async () => {
    const calls = setup();
    await screen.findByDisplayValue('ফিস প্লেট ৭৫ পাঃ এ');
    await userEvent.click(screen.getByRole('switch', { name: 'Flagged only' }));
    await waitFor(() => expect(calls.query.some((q) => q.includes('flagged=1'))).toBe(true));
    await userEvent.type(screen.getByPlaceholderText('Search by name'), 'রেল{Enter}');
    await waitFor(() => expect(calls.query.some((q) => q.includes('q='))).toBe(true));
  });

  it('approves only after the confirmation', async () => {
    const calls = setup();
    await userEvent.click(await screen.findByRole('button', { name: 'Approve batch' }));
    const popup = await screen.findByText(
      'Create the items now? Nothing can be changed afterwards.',
    );
    expect(calls.approve).toBe(0);
    await userEvent.click(
      within(popup.closest('.ant-popover') as HTMLElement).getByRole('button', { name: /ok/i }),
    );
    await waitFor(() => expect(calls.approve).toBe(1));
  });

  it('is read-only once the batch is approved', async () => {
    setup('APPROVED');
    expect(await screen.findByText('ফিস প্লেট ৭৫ পাঃ এ')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Approve batch' })).toBeNull();
    expect(screen.queryByDisplayValue('ফিস প্লেট ৭৫ পাঃ এ')).toBeNull();
  });

  it('writes the numbers in Bangla digits when the language is Bangla', async () => {
    await act(() => i18n.changeLanguage('bn'));
    setup();
    expect(await screen.findByText('৫২৬')).toBeInTheDocument();
    expect(screen.getByText('মূল সারি')).toBeInTheDocument();
  });

  it('asks for the first upload when there is no batch yet', async () => {
    server.use(http.get('*/api/v1/br/item-cleanup/', () => HttpResponse.json([])));
    renderApp(<CleanupPage />);
    expect(await screen.findByText(/No batch yet/)).toBeInTheDocument();
  });
});
