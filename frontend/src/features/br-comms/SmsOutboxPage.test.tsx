import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { Route, Routes } from 'react-router';
import { BrOutlet } from '@/layouts/br/BrOutlet';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';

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

const ROW = {
  id: 'r1',
  to: '+8801730000228',
  sender: 'BR PWAY',
  text: 'আপনার কোড ১২৩৪৫৬',
  encoding: 'UCS2',
  parts: 1,
  status: 'MOCKED',
  provider: 'mock',
  created_at: '2026-12-21T08:00:00Z',
};

function at(permissions: string[], demo: boolean, seen: string[] = []) {
  server.use(
    http.get('*/api/v1/me/', () => HttpResponse.json(me(permissions))),
    http.get('*/api/v1/br/config/', () =>
      HttpResponse.json({ demo_mode: demo, default_lang: 'en', logo_url: '/x.png' }),
    ),
    http.get('*/api/v1/br/dev/sms-outbox/', ({ request }) => {
      seen.push(new URL(request.url).search);
      return HttpResponse.json({ count: 1, results: [ROW] });
    }),
  );
  return renderApp(
    <Routes>
      <Route element={<BrOutlet />}>
        <Route path="*" element={<p>core page</p>} />
      </Route>
    </Routes>,
    '/br/dev/sms-outbox',
  );
}

describe('SmsOutboxPage', () => {
  it('lists what the mock adapter took, with the code the message carries', async () => {
    at(['br.notify.log'], false);
    expect(await screen.findByText('আপনার কোড ১২৩৪৫৬')).toBeInTheDocument();
    expect(screen.getByText('+8801730000228')).toBeInTheDocument();
    expect(screen.getByText('Mocked')).toBeInTheDocument();
  });

  it('is open to everyone while the demo bar is on', async () => {
    at([], true);
    expect(await screen.findByText('আপনার কোড ১২৩৪৫৬')).toBeInTheDocument();
  });

  it('is refused without the permission outside demo mode', async () => {
    at([], false);
    expect(await screen.findByText(/not allowed|permission/i)).toBeInTheDocument();
    expect(screen.queryByText('আপনার কোড ১২৩৪৫৬')).toBeNull();
  });

  it('searches by number on the server', async () => {
    const seen: string[] = [];
    at(['br.notify.log'], false, seen);
    await screen.findByText('+8801730000228');
    await userEvent.type(screen.getByPlaceholderText('Search by number'), '0228{Enter}');
    await screen.findByText('+8801730000228');
    expect(seen.some((s) => s.includes('to=0228'))).toBe(true);
  });
});
