import { screen } from '@testing-library/react';
import type { renderApp as renderAppType } from '@/test/render';
import type { RequireAuth as RequireAuthType } from './RequireAuth';
import { loginPath, returnTo } from './returnTo';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { Route, Routes, useLocation } from 'react-router';
import type { Me, MePermission } from '../api/me';
import { can, useCan } from './useCan';
import { renderHook } from '@testing-library/react';

describe('the page after the login', () => {
  it('is the one the person asked for', () => {
    const path = '/br/stock?item=ERC&q=1';
    expect(returnTo(loginPath(path).replace('/login', ''))).toBe(path);
    expect(loginPath('/')).toBe('/login');
    expect(returnTo('')).toBe('/');
  });

  it.each(['//evil.example', '/\\evil.example', 'https://evil.example', 'javascript:x', '/login'])(
    'is never %s',
    (next) => expect(returnTo(`?next=${encodeURIComponent(next)}`)).toBe('/'),
  );
});

describe('can / useCan', () => {
  const perm = (code: string, over: Partial<MePermission> = {}): MePermission => ({
    code,
    name_en: code,
    name_bn: code,
    is_sensitive: false,
    everything: false,
    org_unit_ids: [],
    warehouse_ids: [],
    ...over,
  });
  const me = (over: Partial<Me> = {}): Me => ({
    id: 'u1',
    username: 'abul',
    email: '',
    display_name: 'Abul',
    is_active: true,
    is_super_admin: false,
    last_login_at: null,
    profile: { designation: '', phone: '', photo_path: '', org_unit: null },
    preferences: {
      language: 'en',
      theme: 'classic',
      primary_color: '',
      background_color: '',
      text_color: '',
      density: 'comfortable',
      saved_filters: {},
      dashboard_layout_id: '',
    },
    organizations: [],
    permissions: [],
    permissions_organization: 'o1',
    ...over,
  });

  it('permits nothing without a user or without the permission', () => {
    expect(can(undefined, 'users.user.view')).toBe(false);
    expect(can(me(), 'users.user.view')).toBe(false);
  });

  it('honours the scope of a permission', () => {
    const user = me({
      permissions: [
        perm('users.user.view', { everything: true }),
        perm('users.employee.view', { org_unit_ids: ['unit-a'], warehouse_ids: ['wh-a'] }),
      ],
    });
    expect(can(user, 'users.user.view')).toBe(true);
    expect(can(user, 'users.user.view', 'anything')).toBe(true);
    expect(can(user, 'users.employee.view')).toBe(true);
    expect(can(user, 'users.employee.view', 'wh-a')).toBe(true);
    expect(can(user, 'users.employee.view', 'unit-a')).toBe(true);
    expect(can(user, 'users.employee.view', 'wh-b')).toBe(false);
  });

  it('a super admin can do everything', () => {
    expect(can(me({ is_super_admin: true }), 'anything.at.all', 'x')).toBe(true);
  });

  it('useCan reads the permissions from the cached /me/ record', () => {
    const client = new QueryClient();
    client.setQueryData(
      ['me', null],
      me({ permissions: [perm('rbac.role.view', { everything: true })] }),
    );
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    const { result } = renderHook(() => useCan(), { wrapper });
    expect(result.current('rbac.role.view')).toBe(true);
    expect(result.current('rbac.role.edit')).toBe(false);
  });
});

describe('RequireAuth', () => {
  const check = vi.fn();
  let status = '';
  let RequireAuth: typeof RequireAuthType;
  let renderApp: typeof renderAppType;

  // importing the app takes seconds on a busy machine: it happens here, not inside a test's time
  beforeAll(async () => {
    vi.resetModules();
    vi.doMock('./AuthProvider', () => ({ useAuth: () => ({ status, check }) }));
    ({ RequireAuth } = await import('./RequireAuth'));
    ({ renderApp } = await import('@/test/render'));
  }, 90_000);

  function Where() {
    const { pathname, search } = useLocation();
    return <p data-testid="where">{pathname + search}</p>;
  }
  function renderGuard(as: string) {
    status = as;
    renderApp(
      <Routes>
        <Route path="/login" element={<Where />} />
        <Route path="*" element={<RequireAuth>secret page</RequireAuth>} />
      </Routes>,
      '/br/stock?item=1',
    );
  }

  it('sends a signed-out visitor to the login page, which knows the page they wanted', () => {
    renderGuard('unauthenticated');
    expect(screen.getByTestId('where')).toHaveTextContent('/login?next=%2Fbr%2Fstock%3Fitem%3D1');
    expect(screen.queryByText('secret page')).not.toBeInTheDocument();
  });

  it('shows nothing before the server has answered', () => {
    renderGuard('loading');
    expect(screen.queryByText('secret page')).not.toBeInTheDocument();
    expect(screen.queryByTestId('where')).not.toBeInTheDocument();
  });

  it('offers to try again when the server cannot be reached', () => {
    renderGuard('error');
    screen.getByRole('button').click();
    expect(check).toHaveBeenCalled();
  });

  it('shows the page only when authenticated', () => {
    renderGuard('authenticated');
    expect(screen.getByText('secret page')).toBeInTheDocument();
  });
});
