import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { Route, Routes } from 'react-router';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { BrOutlet } from './BrOutlet';

const me = (permissions: string[]) => ({
  id: '1',
  username: 'x',
  email: 'x@x.test',
  display_name: 'X',
  is_active: true,
  is_super_admin: false,
  last_login_at: null,
  profile: { designation: '', phone: '', photo_path: '', org_unit: null },
  preferences: { language: 'en' },
  organizations: [],
  permissions: permissions.map((code) => ({
    code,
    everything: true,
    warehouse_ids: [],
    org_unit_ids: [],
  })),
  permissions_organization: null,
});

function at(path: string, permissions: string[]) {
  server.use(
    http.get('*/api/v1/me/', () => HttpResponse.json(me(permissions))),
    http.get('*/api/v1/br/offices/tree/', () => HttpResponse.json([])),
  );
  return renderApp(
    <Routes>
      <Route element={<BrOutlet />}>
        <Route path="*" element={<p>core page</p>} />
      </Route>
    </Routes>,
    path,
  );
}

describe('BrOutlet', () => {
  it('serves /br/org itself for a person who may view the organogram', async () => {
    at('/br/org', ['br.org.view']);
    expect(
      await screen.findByRole('heading', { name: /Organogram|অর্গানোগ্রাম/ }),
    ).toBeInTheDocument();
    expect(screen.queryByText('core page')).toBeNull();
  });

  it('shows "not allowed" without br.org.view', async () => {
    at('/br/org', []);
    expect(await screen.findByText(/not allowed|permission|অনুমতি/i)).toBeInTheDocument();
  });

  it('leaves every other path to the core router', () => {
    at('/stock/items', []);
    expect(screen.getByText('core page')).toBeInTheDocument();
  });
});
