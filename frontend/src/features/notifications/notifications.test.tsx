import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { HttpResponse, http } from 'msw';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { meFixture, page, perm, serveMe } from '@/test/fixtures';
import EmailSettingsPage from './EmailSettingsPage';
import NotificationsPage from './NotificationsPage';

const note = (over = {}) => ({
  id: 'n1',
  event_type: 'rbac.assignment.created',
  title: 'A role was given to you',
  body: 'Store keeper',
  link: '/admin/users/u1',
  read_at: null,
  created_at: '2026-12-18T05:00:00Z',
  ...over,
});

describe('NotificationsPage', () => {
  it('shows the empty state', async () => {
    server.use(http.get('*/api/v1/notifications/', () => HttpResponse.json(page([]))));
    renderApp(<NotificationsPage />);
    expect(await screen.findByText('No notifications')).toBeInTheDocument();
  });

  it('marks everything read', async () => {
    let done = false;
    server.use(
      http.get('*/api/v1/notifications/', () => HttpResponse.json(page([note()]))),
      http.post('*/api/v1/notifications/read-all/', () => {
        done = true;
        return new HttpResponse(null, { status: 204 });
      }),
    );
    renderApp(<NotificationsPage />);
    await screen.findByText('A role was given to you');
    await userEvent.setup().click(screen.getByRole('button', { name: 'Mark all read' }));
    await waitFor(() => expect(done).toBe(true));
  });
});

describe('EmailSettingsPage', () => {
  const stored = {
    configured: true,
    has_password: true,
    host: 'smtp.example.test',
    port: 587,
    security: 'TLS',
    username: 'mailer',
    from_email: 'store@example.test',
    from_name: '',
    reply_to: '',
    admin_bcc: '',
    timeout: 10,
    is_active: true,
  };

  beforeEach(() => {
    serveMe(meFixture({ permissions: [perm('settings.email.manage')] }));
    server.use(http.get('*/api/v1/email-config/', () => HttpResponse.json(stored)));
  });

  it('never fills in the password, and saving without typing one does not send it', async () => {
    let sent: Record<string, unknown> | null = null;
    server.use(
      http.put('*/api/v1/email-config/', async ({ request }) => {
        sent = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json(stored);
      }),
    );
    renderApp(<EmailSettingsPage />);
    expect(await screen.findByLabelText('Password')).toHaveValue('');
    await userEvent.setup().click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByText('E-mail settings saved.')).toBeInTheDocument();
    expect(sent).not.toHaveProperty('password');
    expect(sent).toMatchObject({ host: 'smtp.example.test', port: 587 });
  });

  it('reports a sent test', async () => {
    server.use(
      http.post('*/api/v1/email-config/test/', () => HttpResponse.json({ sent: true, error: '' })),
    );
    renderApp(<EmailSettingsPage />);
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Send test email' }));
    expect(await screen.findByText('The test e-mail was sent.')).toBeInTheDocument();
  });

  it('says why a test failed', async () => {
    server.use(
      http.post('*/api/v1/email-config/test/', () =>
        HttpResponse.json({ sent: false, error: 'authentication_failed' }),
      ),
    );
    renderApp(<EmailSettingsPage />);
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Send test email' }));
    expect(
      await screen.findByText('The server did not accept the username or password.'),
    ).toBeInTheDocument();
  });
});
