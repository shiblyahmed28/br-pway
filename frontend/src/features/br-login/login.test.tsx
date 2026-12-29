import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { Route, Routes } from 'react-router';
import { useBellCount } from '@/api/brComms';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { Component as First } from './FirstLoginRoute';
import { Component as Forgot } from './ForgotRoute';
import { Component as Login } from './LoginRoute';

const auth = vi.hoisted(() => ({ status: 'unauthenticated', ended: false, check: vi.fn() }));
vi.mock('@/auth/AuthProvider', () => ({ useAuth: () => auth }));

const sent = {
  next: 'code',
  ticket: 't1',
  masked_target: '01712-xxx678',
  resend_after: 60,
  sent: true,
};
const failure = (code: string, message: string, status = 400) =>
  HttpResponse.json(
    { error: { code, message, message_en: message, message_bn: message, details: [] } },
    { status },
  );
const asked: Record<string, unknown>[] = [];
/** The server's answer to one step; what was sent is kept in `asked`. */
const answer = (path: string, reply: () => Response) =>
  server.use(
    http.post(`*/api/v1/auth/${path}/`, async ({ request }) => {
      asked.push({ path, ...((await request.json()) as object) });
      return reply();
    }),
  );
const typeCode = async (code: string) => {
  await userEvent.click((await screen.findAllByRole('textbox'))[0]!);
  await userEvent.keyboard(code);
};

function open(route: string) {
  renderApp(
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/login/first" element={<First />} />
      <Route path="/login/forgot" element={<Forgot />} />
      <Route path="/br/stock" element={<p>stock page</p>} />
    </Routes>,
    route,
  );
}
async function numberAndPassword() {
  await userEvent.type(screen.getByLabelText('Mobile number'), '01712345678');
  await userEvent.type(screen.getByLabelText('Password'), 'rail-7-sleeper');
  await userEvent.click(screen.getByRole('button', { name: 'Log in' }));
}

beforeEach(async () => {
  asked.length = 0;
  Object.assign(auth, { status: 'unauthenticated', ended: false });
  auth.check.mockClear();
  await act(() => i18n.changeLanguage('en'));
});

describe('the login page', () => {
  it('asks for number and password, then the code, then the server who is signed in', async () => {
    answer('login', () => HttpResponse.json(sent));
    answer('code/confirm', () => HttpResponse.json({ next: 'done' }));
    open('/login');
    await numberAndPassword();
    expect(await screen.findByText(/sent a 6-digit code to 01712-xxx678/)).toBeInTheDocument();
    expect(screen.queryByRole('checkbox')).toBeNull(); // every login needs the code: nothing to remember
    expect(screen.getByRole('button', { name: 'Send a new code' })).toBeDisabled();
    await typeCode('123456');
    await waitFor(() => expect(auth.check).toHaveBeenCalledTimes(1));
    expect(asked).toEqual([
      { path: 'login', mobile: '01712345678', password: 'rail-7-sleeper' },
      { path: 'code/confirm', ticket: 't1', code: '123456', remember: false },
    ]);
  });

  it('offers to remember the computer only when that counts', async () => {
    answer('login', () => HttpResponse.json({ ...sent, can_remember: true }));
    answer('code/confirm', () => HttpResponse.json({ next: 'done' }));
    open('/login');
    await numberAndPassword();
    await userEvent.click(await screen.findByRole('checkbox', { name: 'Remember this computer' }));
    await typeCode('123456');
    await waitFor(() => expect(asked.at(-1)).toMatchObject({ remember: true }));
  });

  it('shows why the server refused, and clears a wrong code', async () => {
    answer('login', () => failure('login_invalid', 'The number or the password is wrong.'));
    open('/login');
    await numberAndPassword();
    expect(await screen.findByRole('alert')).toHaveTextContent('number or the password is wrong');
    answer('login', () => HttpResponse.json(sent));
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }));
    answer('code/confirm', () => failure('code_invalid', 'The code is wrong.'));
    await typeCode('111111');
    expect(await screen.findByText('The code is wrong.')).toBeInTheDocument();
    for (const box of screen.getAllByRole('textbox')) expect(box).toHaveValue('');
    expect(auth.check).not.toHaveBeenCalled();
  });

  it('offers e-mail when the SMS could not be sent', async () => {
    answer('login', () => HttpResponse.json({ ...sent, sent: false, resend_after: 0 }));
    answer('code/resend', () => HttpResponse.json({ ...sent, masked_target: 'r***@x.com' }));
    open('/login');
    await numberAndPassword();
    expect(await screen.findByText(/could not be sent/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Send the code by e-mail' }));
    expect(await screen.findByText(/code to r\*\*\*@x.com/)).toBeInTheDocument();
    expect(asked.at(-1)).toEqual({ path: 'code/resend', ticket: 't1', channel: 'email' });
  });

  it('takes no code while the last one belongs to an earlier login (BUG-215)', async () => {
    answer('login', () => HttpResponse.json({ ...sent, sent: false, resend_after: 40 }));
    open('/login');
    await numberAndPassword();
    expect(await screen.findByText(/was for the earlier try/)).toBeInTheDocument();
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send a new code' })).toBeDisabled();
  });

  it('starts again when the login took too long', async () => {
    answer('login', () => HttpResponse.json(sent));
    answer('code/confirm', () => failure('login_restart', 'Start again.'));
    open('/login');
    await numberAndPassword();
    await typeCode('123456');
    await userEvent.click(await screen.findByRole('button', { name: 'Back to login' }));
    expect(screen.getByLabelText('Mobile number')).toBeInTheDocument();
  });

  it('says that the session ended, and brings the person back to the page', async () => {
    auth.ended = true;
    open('/login?next=/br/stock');
    expect(screen.getByText('Your session has ended. Log in again.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'First login' })).toHaveAttribute(
      'href',
      '/login/first?next=/br/stock',
    );
  });

  it('sends a signed-in person on', () => {
    auth.status = 'authenticated';
    open('/login?next=/br/stock');
    expect(screen.getByText('stock page')).toBeInTheDocument();
  });

  it('is there in Bangla, with Bangla digits', async () => {
    await act(() => i18n.changeLanguage('bn'));
    answer('code', () => HttpResponse.json(sent));
    open('/login/first');
    await userEvent.type(screen.getByLabelText('মোবাইল নম্বর'), '০১৭১২৩৪৫৬৭৮');
    await userEvent.click(screen.getByRole('button', { name: 'কোড পাঠান' }));
    expect(await screen.findByText(/(৬০|৫৯) সেকেন্ড পরে/)).toBeInTheDocument();
  });
});

describe.each([
  ['/login/first', 'FIRST_LOGIN'],
  ['/login/forgot', 'RESET'],
])('%s', (route, flow) => {
  it('asks for the number, the code and a new password, and does not say whether the number exists', async () => {
    answer('code', () => HttpResponse.json(sent));
    answer('code/confirm', () => HttpResponse.json({ next: 'password', ticket: 't2' }));
    answer('password', () => HttpResponse.json({ next: 'done' }));
    open(route);
    await userEvent.type(screen.getByLabelText('Mobile number'), '01712345678');
    await userEvent.click(screen.getByRole('button', { name: 'Send the code' }));
    expect(await screen.findByText(/If 01712-xxx678 is registered/)).toBeInTheDocument();
    await typeCode('123456');
    await userEvent.type(await screen.findByLabelText('New password'), 'rail-7-sleeper');
    await userEvent.type(screen.getByLabelText('The same again'), 'rail-7-slee');
    await userEvent.click(screen.getByRole('button', { name: 'Save and log in' }));
    expect(await screen.findByText('The two passwords differ.')).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText('The same again'), 'per');
    await userEvent.click(screen.getByRole('button', { name: 'Save and log in' }));
    await waitFor(() => expect(auth.check).toHaveBeenCalled());
    expect(asked[0]).toEqual({ path: 'code', mobile: '01712345678', flow });
    expect(asked.at(-1)).toEqual({
      path: 'password',
      ticket: 't2',
      new_password: 'rail-7-sleeper',
    });
  });
});

it('a question the page asks on its own is marked, so it does not keep the session open (CO-242)', async () => {
  let mark: string | null = null;
  server.use(
    http.get('*/api/v1/br/notify/inbox/unread-count/', ({ request }) => {
      mark = request.headers.get('x-background');
      return HttpResponse.json({ unread: 2 });
    }),
  );
  function Bell() {
    return <p>{useBellCount().data?.unread}</p>;
  }
  renderApp(<Bell />);
  expect(await screen.findByText('2')).toBeInTheDocument();
  expect(mark).toBe('1');
});
