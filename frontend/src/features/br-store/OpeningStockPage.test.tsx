import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import type { OpeningApproval } from '@/api/brOpening';
import OpeningStockPage from './OpeningStockPage';

const OFFICE = 'SSAE/WAY-CML';
const ITEM = {
  id: 'i1',
  code: 'PW-FISH-00001',
  name_bn: 'ফিস প্লেট ৭৫ পাঃ এ',
  name_en: 'Fish plate 75A',
  unit: 'NOS',
  ft_in: false,
  pools: ['IMP'],
};
const DETAIL = {
  id: 'sess-1' as string | null,
  office: OFFICE,
  office_name_bn: 'কুমিল্লা',
  office_name_en: 'Cumilla',
  status: 'DRAFT',
  version: 2,
  lines: [
    {
      item: 'i1',
      item_code: ITEM.code,
      pool: 'IMP',
      grade: 'NEW',
      qty: '7.000',
      unit_rate: '100.00',
    },
  ],
  approval: null as OpeningApproval | null,
  send_back_note: '',
  submitted_at: null,
  approved_at: null,
  locked_at: null,
  core_document_id: null,
  can_enter: true,
  can_approve: false,
};

interface Calls {
  put: unknown[];
  submit: number;
  approve: number;
  back: unknown[];
  upload: string[];
}

function setup(over: Partial<typeof DETAIL> = {}, offices = 1) {
  const calls: Calls = { put: [], submit: 0, approve: 0, back: [], upload: [] };
  const detail = { ...DETAIL, ...over };
  server.use(
    http.get('*/api/v1/br/opening/', () =>
      HttpResponse.json(
        Array.from({ length: offices }, (_, i) => ({
          office: i === 0 ? OFFICE : 'SSAE/WAY-LKM',
          name_bn: 'কুমিল্লা',
          name_en: i === 0 ? 'Cumilla' : 'Laksam',
          status: detail.status,
          lines: 1,
          locked_at: null,
        })),
      ),
    ),
    http.get('*/api/v1/attachments/', () => HttpResponse.json({ count: 0, results: [] })),
    http.get('*/api/v1/br/opening/SSAE/WAY-CML/grid/', () =>
      HttpResponse.json({ progress: { filled: 1, total: 4 }, count: 1, results: [ITEM] }),
    ),
    http.get('*/api/v1/br/opening/SSAE/WAY-CML/', () => HttpResponse.json(detail)),
    http.put('*/api/v1/br/opening/SSAE/WAY-CML/lines/', async ({ request }) => {
      calls.put.push(await request.json());
      return HttpResponse.json({ saved: 1, removed: 0 });
    }),
    http.post('*/api/v1/br/opening/SSAE/WAY-CML/submit/', () => {
      calls.submit += 1;
      return HttpResponse.json({ ...detail, status: 'SUBMITTED' });
    }),
    http.post('*/api/v1/br/opening/SSAE/WAY-CML/approve/', () => {
      calls.approve += 1;
      return HttpResponse.json({ ...detail, status: 'LOCKED' });
    }),
    http.post('*/api/v1/br/opening/SSAE/WAY-CML/send-back/', async ({ request }) => {
      calls.back.push(await request.json());
      return HttpResponse.json({ ...detail, status: 'DRAFT' });
    }),
    http.post('*/api/v1/br/opening/SSAE/WAY-CML/import/', ({ request }) => {
      calls.upload.push(new URL(request.url).search);
      return HttpResponse.json({
        rows: 3,
        filled: 2,
        saved: false,
        errors: [
          {
            row: 3,
            field: 'pool',
            code: 'pool',
            message: 'Unknown stock category.',
            message_bn: 'অজানা স্টক ক্যাটাগরি।',
          },
        ],
      });
    }),
  );
  renderApp(<OpeningStockPage />);
  return calls;
}

const approver = {
  status: 'SUBMITTED',
  can_enter: false,
  can_approve: true,
  approval: {
    status: 'PENDING',
    current_step: 0,
    steps: [{ resolver: 'office_in_charge', approvers: 1 }],
    waiting_on_me: true,
  },
};

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

describe('OpeningStockPage', () => {
  it('shows the stepper, the progress and the saved quantities', async () => {
    setup();
    expect(await screen.findByText('PW-FISH-00001')).toBeInTheDocument();
    expect(screen.getByText('In-Charge / AEN approval')).toBeInTheDocument();
    expect(screen.getByText('1 of 4 filled')).toBeInTheDocument();
    expect(await screen.findByLabelText('New PW-FISH-00001 IMP')).toHaveValue('7');
    expect(screen.getByLabelText('Unit rate (৳) PW-FISH-00001 IMP')).toHaveValue('100.00');
  });

  it('saves only what was typed, as lines with the rate of the row', async () => {
    const calls = setup();
    const sh = await screen.findByLabelText('S/H PW-FISH-00001 IMP');
    await userEvent.type(sh, '2');
    await userEvent.click(screen.getByRole('button', { name: 'Save draft' }));
    await waitFor(() => expect(calls.put).toHaveLength(1));
    expect(calls.put[0]).toEqual({
      lines: [{ item: 'i1', pool: 'IMP', grade: 'SH', qty: '2', unit_rate: '100.00' }],
    });
  });

  it('saves the draft and then sends it for approval', async () => {
    const calls = setup();
    await userEvent.type(await screen.findByLabelText('U/S PW-FISH-00001 IMP'), '1');
    await userEvent.click(screen.getByRole('button', { name: 'Send for approval' }));
    await waitFor(() => expect(calls.submit).toBe(1));
    expect(calls.put).toHaveLength(1);
  });

  it('lets the approver approve or send back, and a reason is required', async () => {
    const calls = setup(approver);
    expect(
      await screen.findByText('Waiting for approval', { selector: '.ant-tag' }),
    ).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Send for approval' })).toBeNull();
    expect(screen.getByLabelText('New PW-FISH-00001 IMP')).toBeDisabled();
    await userEvent.click(screen.getByRole('button', { name: 'Send back' }));
    const ok = await screen.findAllByRole('button', { name: 'Send back' });
    expect(ok.at(-1)).toBeDisabled();
    await userEvent.type(screen.getByPlaceholderText('Reason'), 'Count again');
    await userEvent.click((await screen.findAllByRole('button', { name: 'Send back' })).at(-1)!);
    await waitFor(() => expect(calls.back).toEqual([{ comment: 'Count again' }]));
    await userEvent.click(screen.getByRole('button', { name: 'Approve' }));
    await waitFor(() => expect(calls.approve).toBe(1));
  });

  it('shows no approve buttons to someone who is not waited on', async () => {
    setup({ ...approver, approval: { ...approver.approval, waiting_on_me: false } });
    await screen.findByText('PW-FISH-00001');
    expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull();
  });

  it('is read-only once locked', async () => {
    setup({ status: 'LOCKED', can_enter: true });
    expect(await screen.findByText(/Locked\. The opening balance is posted/)).toBeInTheDocument();
    expect(screen.getByLabelText('New PW-FISH-00001 IMP')).toBeDisabled();
    expect(screen.queryByRole('button', { name: 'Save draft' })).toBeNull();
  });

  it('shows the supporting papers of the session', async () => {
    setup();
    expect(await screen.findByText('Supporting papers')).toBeInTheDocument();
  });

  it('shows the send-back note on a draft', async () => {
    setup({ send_back_note: 'Count the fish plates again' });
    expect(await screen.findByText('Count the fish plates again')).toBeInTheDocument();
  });

  it('reports the Excel row errors and sends check-only as asked', async () => {
    const calls = setup();
    const realFetch = globalThis.fetch;
    const spy = vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
      if (init?.method === 'POST' && init.body instanceof FormData) {
        calls.upload.push(String(input));
        return Promise.resolve(
          Response.json({
            rows: 3,
            filled: 2,
            saved: false,
            errors: [
              {
                row: 3,
                field: 'pool',
                code: 'pool',
                message: 'Unknown stock category.',
                message_bn: 'অজানা স্টক ক্যাটাগরি।',
              },
            ],
          }),
        );
      }
      return realFetch(input, init);
    });
    try {
      await userEvent.click(await screen.findByRole('tab', { name: 'Upload from Excel' }));
      await userEvent.click(screen.getByRole('switch', { name: 'Check only (do not save)' }));
      await userEvent
        .setup({ applyAccept: false })
        .upload(document.querySelector('input[type=file]')!, new File(['x'], 'o.xlsx'));
      expect(
        await screen.findByText('1 rows have problems. Nothing was saved.'),
      ).toBeInTheDocument();
      expect(screen.getByText('Unknown stock category.')).toBeInTheDocument();
      expect(calls.upload[0]).toContain('/import/?check=1');
    } finally {
      spy.mockRestore();
    }
  });

  it('offers a store picker when the person reaches several stores', async () => {
    setup({}, 2);
    expect(await screen.findByLabelText('Store')).toBeInTheDocument();
  });

  it('writes the numbers in Bangla digits when the language is Bangla', async () => {
    await act(() => i18n.changeLanguage('bn'));
    setup();
    expect(await screen.findByText('৪টির মধ্যে ১টি পূরণ হয়েছে')).toBeInTheDocument();
  });
});
