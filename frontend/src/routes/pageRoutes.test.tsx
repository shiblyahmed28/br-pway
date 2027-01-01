import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { renderPages } from '@/test/render';
import { server } from '@/test/server';
import { BR_MENU } from '@/layouts/br/menu';
import { PAGE_ROUTES } from './pageRoutes';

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
  return renderPages(path);
}

describe('the page table', () => {
  it('opens /br/org for a person who may view the organogram', async () => {
    at('/br/org', ['br.org.view']);
    expect(
      await screen.findByRole('heading', { name: /Organogram|অর্গানোগ্রাম/ }),
    ).toBeInTheDocument();
  });

  it('shows "not allowed" without br.org.view', async () => {
    at('/br/org', []);
    expect(await screen.findByText(/not allowed|permission|অনুমতি/i)).toBeInTheDocument();
  });

  it('has no page of the old base any more', async () => {
    at('/stock/lots', []);
    expect(await screen.findByText(/Page not found|পাতাটি পাওয়া যায়নি/)).toBeInTheDocument();
  });

  it('turns a link in an old message into the page that shows the paper now', async () => {
    server.use(http.get('*/api/v1/br/*', () => HttpResponse.json({ results: [], count: 0 })));
    const requisition = at('/requisitions/r1', []);
    await waitFor(() =>
      expect(requisition.router.state.location).toMatchObject({
        pathname: '/br/requisitions',
        search: '?id=r1',
      }),
    );
    const transfer = at('/transfers/t1', []);
    await waitFor(() => expect(transfer.router.state.location.pathname).toBe('/br/transfer'));
  });

  it('gives every menu entry a page', () => {
    const paths = PAGE_ROUTES.flatMap(function own(r): string[] {
      return [...(r.path ? [r.path] : []), ...(r.children ?? []).flatMap(own)];
    });
    for (const entry of BR_MENU) expect(paths, entry.key).toContain(entry.route.split('?')[0]);
  });
});
