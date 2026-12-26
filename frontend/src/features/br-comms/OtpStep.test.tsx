import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { Route, Routes } from 'react-router';
import i18n from '@/i18n';
import { BrShell } from '@/layouts/br/BrShell';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { OtpStep } from './OtpStep';
import { SetPasswordPage } from './SetPasswordPage';
import OtpPreferencePage from './OtpPreferencePage';

const signOut = vi.fn();
vi.mock('@/auth/AuthProvider', () => ({
  useAuth: () => ({ signOut, user: { profile: { name: 'X' } }, status: 'authenticated' }),
}));

const error = (code: string, status: number, details: unknown[] = []) =>
  HttpResponse.json(
    { error: { code, message: code, message_en: code, message_bn: code, details } },
    { status },
  );
function firstBox(): HTMLElement {
  const box = screen.getAllByRole('textbox').at(0);
  if (!box) throw new Error('no code box');
  return box;
}
const SENT = {
  challenge_id: 'c1',
  channel: 'email',
  masked_target: 'r***@x.com',
  resend_after: 60,
};

beforeEach(async () => {
  signOut.mockClear();
  await act(() => i18n.changeLanguage('en'));
});

describe('OtpStep', () => {
  it('sends the code on arrival, names the masked target and opens on the right code', async () => {
    const posts: unknown[] = [];
    const done = vi.fn();
    server.use(
      http.post('*/api/v1/br/otp/send/', async ({ request }) => {
        posts.push(await request.json());
        return HttpResponse.json(SENT);
      }),
      http.post('*/api/v1/br/otp/verify/', async ({ request }) => {
        posts.push(await request.json());
        return HttpResponse.json({ verified: true, purpose: 'LOGIN' });
      }),
    );
    renderApp(<OtpStep onVerified={done} onSignOut={vi.fn()} />);
    expect(await screen.findByText(/r\*\*\*@x\.com/)).toBeInTheDocument();
    expect(screen.getByText(/by e-mail/)).toBeInTheDocument();
    expect(screen.getByText(/ask for a new code in/)).toBeInTheDocument();
    await userEvent.type(firstBox(), '123456');
    await waitFor(() => expect(done).toHaveBeenCalled());
    expect(posts).toEqual([{ purpose: 'LOGIN' }, { challenge_id: 'c1', code: '123456' }]);
    expect(posts.filter((p) => 'purpose' in (p as object))).toHaveLength(1); // sent once, not twice
  });

  it('tells how many tries are left after a wrong code', async () => {
    server.use(
      http.post('*/api/v1/br/otp/send/', () => HttpResponse.json(SENT)),
      http.post('*/api/v1/br/otp/verify/', () =>
        error('otp_invalid', 400, [
          { field: 'attempts_left', code: 'attempts_left', message: '3' },
        ]),
      ),
    );
    renderApp(<OtpStep onVerified={vi.fn()} onSignOut={vi.fn()} />);
    await screen.findByText(/r\*\*\*@x\.com/);
    await userEvent.type(firstBox(), '000000');
    expect(await screen.findByText('Wrong code. 3 tries left.')).toBeInTheDocument();
  });

  it('clears the boxes after a wrong code so the next one can be typed', async () => {
    server.use(
      http.post('*/api/v1/br/otp/send/', () => HttpResponse.json(SENT)),
      http.post('*/api/v1/br/otp/verify/', () =>
        error('otp_invalid', 400, [
          { field: 'attempts_left', code: 'attempts_left', message: '3' },
        ]),
      ),
    );
    renderApp(<OtpStep onVerified={vi.fn()} onSignOut={vi.fn()} />);
    await screen.findByText(/r\*\*\*@x\.com/);
    await userEvent.type(firstBox(), '000000');
    await screen.findByText('Wrong code. 3 tries left.');
    await waitFor(() => {
      for (const box of screen.getAllByRole('textbox')) expect(box).toHaveValue('');
    });
    expect(screen.getByRole('button', { name: /continue|verify/i })).toBeDisabled();
  });

  it('writes the tries left and the wait in Bangla digits when the language is Bangla', async () => {
    await act(() => i18n.changeLanguage('bn'));
    server.use(
      http.post('*/api/v1/br/otp/send/', () => HttpResponse.json(SENT)),
      http.post('*/api/v1/br/otp/verify/', () =>
        error('otp_invalid', 400, [
          { field: 'attempts_left', code: 'attempts_left', message: '3' },
        ]),
      ),
    );
    renderApp(<OtpStep onVerified={vi.fn()} onSignOut={vi.fn()} />);
    expect(await screen.findByText(/৬০ সেকেন্ড/)).toBeInTheDocument();
    await userEvent.type(firstBox(), '000000');
    expect(await screen.findByText(/আর ৩বার/)).toBeInTheDocument();
  });

  it('shows the lock message and no code boxes for a locked account', async () => {
    server.use(http.post('*/api/v1/br/otp/send/', () => error('otp_locked', 403)));
    renderApp(<OtpStep onVerified={vi.fn()} onSignOut={vi.fn()} />);
    expect(await screen.findByText(/locked after failed codes/)).toBeInTheDocument();
    expect(screen.queryAllByRole('textbox')).toHaveLength(0);
  });

  it('says so when there is nowhere to send the code', async () => {
    server.use(http.post('*/api/v1/br/otp/send/', () => error('otp_no_target', 422)));
    renderApp(<OtpStep onVerified={vi.fn()} onSignOut={vi.fn()} />);
    expect(
      await screen.findByText(/No e-mail address or mobile number is on file/),
    ).toBeInTheDocument();
  });
});

describe('BrShell with the gate closed', () => {
  it('shows the code step instead of the app when /me answers otp_required', async () => {
    server.use(
      http.get('*/api/v1/me/', () => error('otp_required', 403)),
      http.get('*/api/v1/br/config/', () =>
        HttpResponse.json({ demo_mode: false, default_lang: 'en', logo_url: '/x.png' }),
      ),
      http.post('*/api/v1/br/otp/send/', () =>
        HttpResponse.json({ ...SENT, channel: 'sms', masked_target: '01911-xxx456' }),
      ),
    );
    renderApp(
      <Routes>
        <Route element={<BrShell />}>
          <Route path="/page" element={<p>page body</p>} />
        </Route>
      </Routes>,
      '/page', // not '/': the BR home redirects to the dashboard
    );
    expect(await screen.findByText(/01911-xxx456/)).toBeInTheDocument();
    expect(screen.getByText(/by SMS/)).toBeInTheDocument();
    expect(screen.queryByText('page body')).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(signOut).toHaveBeenCalled();
  });
});

describe('SetPasswordPage', () => {
  it('asks for the code, then sets the password with no token', async () => {
    const seen: { path: string; auth: string | null; body: unknown }[] = [];
    server.use(
      http.post('*/api/v1/br/auth/set-password/:step/', async ({ request, params }) => {
        seen.push({
          path: String(params.step),
          auth: request.headers.get('Authorization'),
          body: await request.json(),
        });
        return HttpResponse.json(
          params.step === 'request'
            ? { challenge_id: 'c9', masked_target: 'r***@x.com', resend_after: 60 }
            : { ok: true },
        );
      }),
    );
    const signIn = vi.fn();
    renderApp(<SetPasswordPage onSignIn={signIn} />);
    await userEvent.type(screen.getByLabelText('E-mail address or mobile number'), 'rafiq@x.com');
    await userEvent.click(screen.getByRole('button', { name: 'Send the code' }));
    expect(await screen.findByText(/We sent a code to r\*\*\*@x\.com/)).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText('Code'), '123456');
    await userEvent.type(screen.getByLabelText('New password'), 'Strong@Pass123');
    await userEvent.type(screen.getByLabelText('Repeat the password'), 'Strong@Pass123');
    await userEvent.click(screen.getByRole('button', { name: 'Save the password' }));
    expect(await screen.findByText(/Your password is set/)).toBeInTheDocument();
    expect(seen.map((s) => s.path)).toEqual(['request', 'confirm']);
    expect(seen.every((s) => s.auth === null)).toBe(true);
    expect(seen.at(0)?.body).toEqual({ identity: 'rafiq@x.com' });
    expect(seen.at(1)?.body).toEqual({
      challenge_id: 'c9',
      code: '123456',
      new_password: 'Strong@Pass123',
    });
    await userEvent.click(screen.getByRole('button', { name: 'Go to sign in' }));
    expect(signIn).toHaveBeenCalled();
  });

  it('asks by the token of the e-mailed link without typing anything', async () => {
    let body: unknown;
    server.use(
      http.post('*/api/v1/br/auth/set-password/request/', async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({
          challenge_id: 'c1',
          masked_target: '01911-xxx456',
          resend_after: 60,
        });
      }),
    );
    renderApp(<SetPasswordPage token="tok-1" onSignIn={vi.fn()} />);
    // the button is the only "Send the code": the note above it says it in other words
    expect(screen.getAllByText('Send the code')).toHaveLength(1);
    await userEvent.click(screen.getByRole('button', { name: 'Send the code' }));
    expect(await screen.findByText(/01911-xxx456/)).toBeInTheDocument();
    expect(body).toEqual({ token: 'tok-1' });
  });

  it('does not accept two different passwords', async () => {
    server.use(
      http.post('*/api/v1/br/auth/set-password/request/', () =>
        HttpResponse.json({ challenge_id: 'c1', masked_target: 'x', resend_after: 60 }),
      ),
    );
    renderApp(<SetPasswordPage token="t" onSignIn={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Send the code' }));
    await userEvent.type(await screen.findByLabelText('Code'), '123456');
    await userEvent.type(screen.getByLabelText('New password'), 'Strong@Pass123');
    await userEvent.type(screen.getByLabelText('Repeat the password'), 'Different@1234');
    await userEvent.click(screen.getByRole('button', { name: 'Save the password' }));
    expect(await screen.findByText('The two passwords are not the same.')).toBeInTheDocument();
  });

  it('shows a wrong code in plain words', async () => {
    server.use(
      http.post('*/api/v1/br/auth/set-password/request/', () =>
        HttpResponse.json({ challenge_id: 'c1', masked_target: 'x', resend_after: 60 }),
      ),
      http.post('*/api/v1/br/auth/set-password/confirm/', () => error('otp_invalid', 400)),
    );
    renderApp(<SetPasswordPage token="t" onSignIn={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Send the code' }));
    await userEvent.type(await screen.findByLabelText('Code'), '000000');
    await userEvent.type(screen.getByLabelText('New password'), 'Strong@Pass123');
    await userEvent.type(screen.getByLabelText('Repeat the password'), 'Strong@Pass123');
    await userEvent.click(screen.getByRole('button', { name: 'Save the password' }));
    expect(await screen.findByText('The code is wrong or no longer valid.')).toBeInTheDocument();
  });
});

describe('OtpPreferencePage', () => {
  const pref = (over: object) => ({
    mode: 'user_choice',
    can_choose: true,
    channel: 'email',
    has_email: true,
    has_mobile: true,
    ...over,
  });

  it('lets the person choose when the setting is user_choice and saves it', async () => {
    let saved: unknown;
    server.use(
      http.get('*/api/v1/br/otp/preference/', () => HttpResponse.json(pref({}))),
      http.patch('*/api/v1/br/otp/preference/', async ({ request }) => {
        saved = await request.json();
        return HttpResponse.json(pref({ channel: 'sms' }));
      }),
    );
    renderApp(<OtpPreferencePage />);
    await userEvent.click(await screen.findByLabelText('SMS'));
    await waitFor(() => expect(saved).toEqual({ channel: 'sms' }));
  });

  it('only says how codes are sent when the administrator fixed it', async () => {
    server.use(
      http.get('*/api/v1/br/otp/preference/', () =>
        HttpResponse.json(pref({ mode: 'both', can_choose: false })),
      ),
    );
    renderApp(<OtpPreferencePage />);
    expect(
      await screen.findByText(/set how codes are sent: by e-mail and SMS/),
    ).toBeInTheDocument();
    expect(screen.queryByRole('radio')).toBeNull();
  });
});
