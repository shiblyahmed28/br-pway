import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { BellDrawer } from '@/layouts/br/BellDrawer';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import DeliveriesPage from './DeliveriesPage';
import NotificationMatrixPage from './NotificationMatrixPage';
import TemplatesPage from './TemplatesPage';

const MATRIX = {
  channels: ['IN_APP', 'EMAIL', 'SMS', 'PUSH'],
  state: {
    sms: { provider: 'mock', missing: [] as string[], used_today: 12, daily_limit: 1000 },
    push: { provider: 'mock', missing: [] as string[], phones: 3 },
  },
  events: [
    {
      code: 'br.user.created',
      module: 'br_org',
      name_bn: 'ব্যবহারকারী তৈরি',
      name_en: 'User created',
      admin_copy: true,
      rows: [
        {
          recipient_kind: 'SUBJECT',
          channels: { IN_APP: false, EMAIL: true, SMS: false, PUSH: false },
        },
        {
          recipient_kind: 'OFFICE_POST:SSAE',
          channels: { IN_APP: true, EMAIL: false, SMS: false, PUSH: false },
        },
      ],
    },
    {
      code: 'br.req.ready',
      module: 'br_store',
      name_bn: 'মালামাল প্রস্তুত',
      name_en: 'Items ready to collect',
      admin_copy: false,
      rows: [
        {
          recipient_kind: 'REQUESTER',
          channels: { IN_APP: true, EMAIL: false, SMS: true, PUSH: false },
        },
      ],
    },
  ],
};

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
  server.use(http.get('*/api/v1/br/notify/matrix/', () => HttpResponse.json(MATRIX)));
});

describe('NotificationMatrixPage', () => {
  it('shows modules, events, recipient rows, the mock SMS provider and saves only what changed', async () => {
    let sent: unknown;
    server.use(
      http.put('*/api/v1/br/notify/matrix/', async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(MATRIX);
      }),
    );
    renderApp(<NotificationMatrixPage />);
    expect(await screen.findByText('Organisation and users')).toBeInTheDocument();
    expect(screen.getAllByText('Mock (demo)')).toHaveLength(2); // SMS and push
    expect(screen.getByText(/Today 12 of 1000/)).toBeInTheDocument();
    expect(screen.getByText(/Phones with the app: 3/)).toBeInTheDocument();
    expect(screen.getByText('SSAE of the office')).toBeInTheDocument();
    const save = screen.getByRole('button', { name: 'Save changes' });
    expect(save).toBeDisabled();

    const sms = screen.getByRole('switch', { name: 'User created The person it is about SMS' });
    await userEvent.click(sms);
    expect(screen.getByText('1 unsaved change(s)')).toBeInTheDocument();
    await userEvent.click(sms); // back to what is stored: nothing to save
    expect(save).toBeDisabled();
    await userEvent.click(sms);
    await userEvent.click(save);
    await waitFor(() =>
      expect(sent).toEqual({
        cells: [
          {
            event_code: 'br.user.created',
            recipient_kind: 'SUBJECT',
            channel: 'SMS',
            enabled: true,
          },
        ],
      }),
    );
    expect(await screen.findByText('The matrix was saved.')).toBeInTheDocument();
  });

  it('shows Bangla names and labels in Bangla', async () => {
    await act(() => i18n.changeLanguage('bn'));
    renderApp(<NotificationMatrixPage />);
    expect(await screen.findByText('সংগঠন ও ব্যবহারকারী')).toBeInTheDocument();
    expect(screen.getByText('অফিসের SSAE')).toBeInTheDocument();
    expect(screen.getAllByText('মক (ডেমো)')).toHaveLength(2);
    expect(screen.getByText(/আজ ১০০০টির মধ্যে ১২টি/)).toBeInTheDocument();
  });

  it('names the keys that are missing for a real provider', async () => {
    const state = {
      sms: { ...MATRIX.state.sms, provider: 'cloudxino' },
      push: { provider: 'fcm', missing: ['FCM_SERVICE_ACCOUNT_FILE'], phones: 0 },
    };
    server.use(
      http.get('*/api/v1/br/notify/matrix/', () => HttpResponse.json({ ...MATRIX, state })),
    );
    renderApp(<NotificationMatrixPage />);
    expect(await screen.findByText('cloudxino')).toBeInTheDocument();
    expect(
      screen.getByText('fcm: not set up, missing in .env: FCM_SERVICE_ACCOUNT_FILE'),
    ).toBeInTheDocument();
  });
});

describe('Bangla digits (AGENTS rule 10)', () => {
  it('writes the counts of the matrix, the SMS counter and the tries in Bangla digits', async () => {
    await act(() => i18n.changeLanguage('bn'));
    server.use(
      http.get('*/api/v1/br/notify/templates/', () =>
        HttpResponse.json({
          results: [
            {
              event_code: 'br.user.created',
              channel: 'SMS',
              lang: 'bn',
              subject: '',
              body: 'অ',
              source: 'default',
              version: 0,
              variables: [],
            },
          ],
        }),
      ),
      http.post('*/api/v1/br/notify/templates/preview/', () =>
        HttpResponse.json({ subject: '', body: 'অ', encoding: 'UCS2', length: 23, parts: 1 }),
      ),
    );
    const matrix = renderApp(<NotificationMatrixPage />);
    await userEvent.click(
      await screen.findByRole('switch', { name: /ব্যবহারকারী তৈরি যাঁর সম্পর্কে ঘটনা এসএমএস/ }),
    );
    expect(await screen.findByText('১টি অসংরক্ষিত পরিবর্তন')).toBeInTheDocument();
    matrix.unmount();
    renderApp(<TemplatesPage />);
    expect(await screen.findByText('২৩টি অক্ষর, ১টি এসএমএস অংশ (UCS2)')).toBeInTheDocument();
  });
});

describe('TemplatesPage', () => {
  const row = (over: object) => ({
    event_code: 'br.user.created',
    channel: 'SMS',
    lang: 'bn',
    subject: '',
    body: 'অ্যাকাউন্ট {{ office_name }}',
    source: 'default',
    version: 0,
    variables: ['office_name', 'ref'],
    ...over,
  });

  it('says why a push names no values', async () => {
    server.use(
      http.get('*/api/v1/br/notify/templates/', () =>
        HttpResponse.json({
          results: [
            row({ variables: ['office_name'] }),
            row({
              channel: 'PUSH',
              subject: 'P-Way MMS',
              body: 'A paper is waiting.',
              variables: [],
            }),
          ],
        }),
      ),
      http.post('*/api/v1/br/notify/templates/preview/', () =>
        HttpResponse.json({ subject: 'P-Way MMS', body: 'A paper is waiting.' }),
      ),
    );
    renderApp(<TemplatesPage />);
    expect(await screen.findByText('{{ office_name }}')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('combobox', { name: 'Channel' }));
    await userEvent.click(await screen.findByTitle('Push'));
    expect(await screen.findByText(/A push shows on a locked phone/)).toBeInTheDocument();
    expect(screen.getByLabelText('Subject')).toHaveValue('P-Way MMS');
    expect(screen.queryByText('{{ office_name }}')).toBeNull();
  });

  it('previews the wording with sample values and counts SMS parts, then saves', async () => {
    let saved: unknown;
    const previews: unknown[] = [];
    server.use(
      http.get('*/api/v1/br/notify/templates/', () => HttpResponse.json({ results: [row({})] })),
      http.post('*/api/v1/br/notify/templates/preview/', async ({ request }) => {
        previews.push(await request.json());
        return HttpResponse.json({
          subject: '',
          body: 'অ্যাকাউন্ট Cumilla Store',
          encoding: 'UCS2',
          length: 23,
          parts: 1,
        });
      }),
      http.put('*/api/v1/br/notify/templates/', async ({ request }) => {
        saved = await request.json();
        return HttpResponse.json({ version: 1 });
      }),
    );
    renderApp(<TemplatesPage />);
    expect(await screen.findByText('Default wording')).toBeInTheDocument();
    expect(await screen.findByText('অ্যাকাউন্ট Cumilla Store')).toBeInTheDocument();
    expect(screen.getByText('23 characters, 1 SMS part(s) (UCS2)')).toBeInTheDocument();
    expect(screen.getByText('{{ office_name }}')).toBeInTheDocument();
    expect(screen.queryByLabelText('Subject')).toBeNull(); // an SMS has no subject
    expect(previews[0]).toMatchObject({ event_code: 'br.user.created', channel: 'SMS' });

    const box = screen.getByLabelText('Message');
    await userEvent.clear(box);
    await userEvent.type(box, 'নতুন');
    await userEvent.click(screen.getByRole('button', { name: 'Save wording' }));
    await waitFor(() =>
      expect(saved).toEqual({
        event_code: 'br.user.created',
        channel: 'SMS',
        lang: 'bn',
        subject: '',
        body: 'নতুন',
      }),
    );
  });

  it('offers "Back to default" only for the own wording', async () => {
    let deleted = '';
    server.use(
      http.get('*/api/v1/br/notify/templates/', () =>
        HttpResponse.json({ results: [row({ source: 'custom', version: 2 })] }),
      ),
      http.post('*/api/v1/br/notify/templates/preview/', () =>
        HttpResponse.json({ subject: '', body: 'x' }),
      ),
      http.delete('*/api/v1/br/notify/templates/', ({ request }) => {
        deleted = new URL(request.url).search;
        return new HttpResponse(null, { status: 204 });
      }),
    );
    renderApp(<TemplatesPage />);
    expect(await screen.findByText('Your own wording')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Back to default' }));
    await waitFor(() => expect(deleted).toContain('event_code=br.user.created'));
    expect(deleted).toContain('channel=SMS');
    expect(deleted).toContain('lang=bn');
  });

  it('shows the error of wording the server refused in the preview', async () => {
    server.use(
      http.get('*/api/v1/br/notify/templates/', () => HttpResponse.json({ results: [row({})] })),
      http.post('*/api/v1/br/notify/templates/preview/', () =>
        HttpResponse.json(
          {
            error: {
              code: 'template_error',
              message: 'The wording has an error: x',
              message_en: 'The wording has an error: x',
              message_bn: 'লেখায় ত্রুটি আছে।',
              details: [],
            },
          },
          { status: 400 },
        ),
      ),
    );
    renderApp(<TemplatesPage />);
    expect(await screen.findByText(/The wording has an error/)).toBeInTheDocument();
  });
});

describe('DeliveriesPage', () => {
  const failed = {
    id: 'd1',
    event_code: 'br.req.ready',
    event_id: 'e1',
    office_key: 'SSAE/WAY-CML',
    recipient_name: 'Abdul Karim',
    recipient_kind: 'REQUESTER',
    address: '+8801730000228',
    channel: 'SMS',
    lang: 'bn',
    subject: '',
    body: 'মালামাল প্রস্তুত',
    status: 'FAILED',
    attempts: 3,
    next_attempt_at: null,
    sent_at: null,
    error: 'sms_failed',
    ref_type: 'requisition',
    ref_id: 'R1',
    created_at: '2026-12-21T05:00:00Z',
  };

  it('lists the log, filters through the query, shows the detail and sends again', async () => {
    const queries: string[] = [];
    let resent = false;
    server.use(
      http.get('*/api/v1/br/notify/deliveries/', ({ request }) => {
        queries.push(new URL(request.url).search);
        return HttpResponse.json({
          count: 1,
          results: [{ ...failed, status: resent ? 'PENDING' : 'FAILED' }],
        });
      }),
      http.post('*/api/v1/br/notify/deliveries/d1/resend/', () => {
        resent = true;
        return HttpResponse.json({ ...failed, status: 'PENDING', attempts: 0, error: '' });
      }),
    );
    renderApp(<DeliveriesPage />);
    expect(await screen.findByText('Abdul Karim')).toBeInTheDocument();
    expect(screen.getByText('Items ready to collect')).toBeInTheDocument(); // the event's name, from the matrix
    expect(screen.getByText('Failed')).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText('From'), '2026-12-01');
    await waitFor(() => expect(queries.some((q) => q.includes('from=2026-12-01'))).toBe(true));

    await userEvent.click(screen.getByText('Abdul Karim'));
    const drawer = await screen.findByRole('dialog');
    expect(
      within(drawer).getByText('The SMS could not be sent', { exact: false }),
    ).toBeInTheDocument();
    expect(within(drawer).getByText('মালামাল প্রস্তুত')).toBeInTheDocument();
    await userEvent.click(within(drawer).getByRole('button', { name: 'Send again' }));
    expect(await screen.findByText('The message is queued again.')).toBeInTheDocument();
    await waitFor(() =>
      expect(
        within(screen.getByRole('dialog')).queryByRole('button', { name: 'Send again' }),
      ).toBeNull(),
    );
  });

  it('offers no resend for an SMS that was left out because the person has the app', async () => {
    server.use(
      http.get('*/api/v1/br/notify/deliveries/', () =>
        HttpResponse.json({
          count: 1,
          results: [{ ...failed, status: 'SKIPPED', error: 'has_app' }],
        }),
      ),
    );
    renderApp(<DeliveriesPage />);
    await userEvent.click(await screen.findByText('Abdul Karim'));
    const drawer = await screen.findByRole('dialog');
    expect(within(drawer).getByText(/The person has the app/)).toBeInTheDocument();
    expect(within(drawer).queryByRole('button', { name: 'Send again' })).toBeNull();
  });

  it('offers no resend for a message that was sent', async () => {
    server.use(
      http.get('*/api/v1/br/notify/deliveries/', () =>
        HttpResponse.json({ count: 1, results: [{ ...failed, status: 'SENT', error: '' }] }),
      ),
    );
    renderApp(<DeliveriesPage />);
    await userEvent.click(await screen.findByText('Abdul Karim'));
    const drawer = await screen.findByRole('dialog');
    expect(within(drawer).queryByRole('button', { name: 'Send again' })).toBeNull();
  });
});

describe('BellDrawer', () => {
  it('shows BR unread + core unread, lists BR messages, marks one read and follows its link', async () => {
    let read = '';
    server.use(
      http.get('*/api/v1/br/notify/inbox/unread-count/', () => HttpResponse.json({ unread: 2 })),
      http.get('*/api/v1/notifications/unread-count/', () => HttpResponse.json({ count: 1 })),
      http.get('*/api/v1/br/notify/inbox/', () =>
        HttpResponse.json({
          count: 1,
          results: [
            {
              id: 'm1',
              event_code: 'br.opening.locked',
              subject: 'Opening stock locked',
              body: 'Cumilla Store is locked.',
              link: '/br/org',
              office_key: 'SSAE/WAY-CML',
              read_at: null,
              created_at: '2026-12-21T05:00:00Z',
            },
          ],
        }),
      ),
      http.post('*/api/v1/br/notify/inbox/:id/read/', ({ params }) => {
        read = String(params.id);
        return HttpResponse.json({});
      }),
    );
    renderApp(<BellDrawer />);
    expect(await screen.findByTestId('unread-count')).toHaveTextContent('3');
    await userEvent.click(screen.getByRole('button', { name: 'Notifications' }));
    await userEvent.click(await screen.findByText('Opening stock locked'));
    await waitFor(() => expect(read).toBe('m1'));
  });

  it('asks for the messages in the language of the screen and again when the language changes', async () => {
    const asked: string[] = [];
    server.use(
      http.get('*/api/v1/br/notify/inbox/unread-count/', () => HttpResponse.json({ unread: 1 })),
      http.get('*/api/v1/notifications/unread-count/', () => HttpResponse.json({ count: 0 })),
      http.get('*/api/v1/br/notify/inbox/', ({ request }) => {
        asked.push(request.headers.get('Accept-Language') ?? '');
        return HttpResponse.json({ count: 0, results: [] });
      }),
    );
    await i18n.changeLanguage('en');
    renderApp(<BellDrawer />);
    await userEvent.click(await screen.findByRole('button', { name: 'Notifications' }));
    await waitFor(() => expect(asked).toEqual(['en']));
    await act(async () => {
      await i18n.changeLanguage('bn');
    });
    await waitFor(() => expect(asked).toEqual(['en', 'bn']));
    await i18n.changeLanguage('en');
  });

  it('marks everything read and shows nothing on the bell without unread messages', async () => {
    let all = false;
    server.use(
      http.get('*/api/v1/br/notify/inbox/unread-count/', () => HttpResponse.json({ unread: 1 })),
      http.get('*/api/v1/br/notify/inbox/', () => HttpResponse.json({ count: 0, results: [] })),
      http.post('*/api/v1/br/notify/inbox/read-all/', () => {
        all = true;
        return HttpResponse.json({ marked: 1 });
      }),
    );
    renderApp(<BellDrawer />);
    await userEvent.click(await screen.findByRole('button', { name: 'Notifications' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Mark all read' }));
    await waitFor(() => expect(all).toBe(true));
    expect(await screen.findByText('Nothing new.')).toBeInTheDocument();
  });
});
