import { screen } from '@testing-library/react';
import { InMemoryWebStorage } from 'oidc-client-ts';
import { oidcSettings } from './oidc';
import { useCan } from './useCan';
import { renderHook } from '@testing-library/react';

describe('OIDC configuration', () => {
  const settings = oidcSettings('https://inventory.example.test');

  it('uses Authorization Code + PKCE against our own realm, same origin', () => {
    expect(settings.response_type).toBe('code');
    expect(settings.client_id).toBe('si-web');
    expect(settings.authority).toBe('https://inventory.example.test/auth/realms/smart-inventory');
    expect(settings.redirect_uri).toBe('https://inventory.example.test/signin-callback');
    expect(settings.scope).toContain('openid');
  });

  it('keeps tokens in memory only: the user store is not localStorage or sessionStorage', () => {
    const store = settings.userStore as unknown as { _store: unknown };
    expect(store._store).toBeInstanceOf(InMemoryWebStorage);
    expect(store._store).not.toBe(window.localStorage);
    expect(store._store).not.toBe(window.sessionStorage);
  });

  it('renews silently', () => {
    expect(settings.automaticSilentRenew).toBe(true);
  });
});

describe('useCan', () => {
  it('permits nothing until permissions exist (1.4)', () => {
    const { result } = renderHook(() => useCan());
    expect(result.current('inventory.stock.view')).toBe(false);
  });
});

describe('RequireAuth', () => {
  const signIn = vi.fn();
  afterEach(() => signIn.mockClear());

  async function renderGuard(status: string) {
    vi.resetModules();
    vi.doMock('./AuthProvider', () => ({ useAuth: () => ({ status, signIn }) }));
    const { RequireAuth } = await import('./RequireAuth');
    const { renderApp } = await import('@/test/render');
    renderApp(
      <RequireAuth>
        <p>secret page</p>
      </RequireAuth>,
    );
  }

  it('sends a signed-out visitor to Keycloak', async () => {
    await renderGuard('unauthenticated');
    expect(signIn).toHaveBeenCalledWith('/');
  });

  it('does not start a new sign-in while the user is signing out', async () => {
    await renderGuard('signing-out');
    expect(signIn).not.toHaveBeenCalled();
    expect(screen.queryByText('secret page')).not.toBeInTheDocument();
  });

  it('shows the page only when authenticated', async () => {
    await renderGuard('authenticated');
    expect(screen.getByText('secret page')).toBeInTheDocument();
  });
});
