import { act, screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { apiFetch } from '@/api/client';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { AuthProvider, useAuth } from './AuthProvider';

function Status() {
  const { status, ended, signOut } = useAuth();
  return (
    <>
      <p data-testid="status">{`${status}${ended ? ' ended' : ''}`}</p>
      <button onClick={() => void signOut()}>out</button>
    </>
  );
}
const is = (text: string) =>
  waitFor(() => expect(screen.getByTestId('status').textContent).toBe(text));

function start(status: number) {
  server.use(http.get('*/api/v1/me/', () => HttpResponse.json({ id: 'u1' }, { status })));
  renderApp(
    <AuthProvider>
      <Status />
    </AuthProvider>,
  );
}

describe('AuthProvider', () => {
  it.each([
    [200, 'authenticated'],
    [401, 'unauthenticated'],
    [503, 'error'],
  ])('asks the server who is signed in: %i means %s', async (code, text) => {
    start(code);
    await is(text);
  });

  it('notices when the server has ended the session, whatever was asked', async () => {
    start(200);
    await is('authenticated');
    server.use(http.get('*/api/v1/things/', () => new HttpResponse(null, { status: 401 })));
    await act(() => apiFetch('/api/v1/things/').catch(() => undefined));
    await is('unauthenticated ended');
  });

  it('signs out at the server first', async () => {
    let asked = 0;
    start(200);
    await is('authenticated');
    server.use(
      http.post('*/api/v1/auth/logout/', () => {
        asked += 1;
        return new HttpResponse(null, { status: 204 });
      }),
    );
    act(() => screen.getByRole('button', { name: 'out' }).click());
    await is('unauthenticated');
    expect(asked).toBe(1);
  });

  it('does not claim to be signed out when the server did not hear it', async () => {
    start(200);
    await is('authenticated');
    server.use(http.post('*/api/v1/auth/logout/', () => HttpResponse.error()));
    act(() => screen.getByRole('button', { name: 'out' }).click());
    await is('error');
  });
});
