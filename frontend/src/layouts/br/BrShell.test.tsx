import { act, fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { Route, Routes } from 'react-router';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { BrShell, formatShellDate } from './BrShell';

vi.mock('@/auth/AuthProvider', () => ({
  useAuth: () => ({
    signOut: vi.fn(),
    user: { profile: { name: 'Fallback' } },
    status: 'authenticated',
  }),
}));

const me = {
  id: '1',
  username: 'sk',
  email: 'sk@x.test',
  display_name: 'Rahim Uddin',
  is_active: true,
  is_super_admin: false,
  last_login_at: null,
  profile: { designation: 'Store Keeper', phone: '', photo_path: '', org_unit: null },
  preferences: {
    language: 'bn',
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
  permissions_organization: null,
};

function shell(demo = false, ...first: Parameters<typeof server.use>) {
  server.use(
    http.get('*/api/v1/me/', () => HttpResponse.json(me)),
    http.get('*/api/v1/br/config/', () =>
      HttpResponse.json({ demo_mode: demo, default_lang: 'bn', logo_url: '/br/br-logo.png' }),
    ),
  );
  server.use(...first); // asked before the ones above
  return renderApp(
    <Routes>
      <Route element={<BrShell />}>
        <Route path="/page" element={<p>page body</p>} />
      </Route>
    </Routes>,
    '/page', // not '/': the BR home redirects to the dashboard
  );
}

beforeEach(async () => {
  window.localStorage.clear();
  await act(() => i18n.changeLanguage('bn'));
});

describe('BrShell', () => {
  it('renders the Bangla shell: system name, grouped menu, role in the user chip', async () => {
    shell();
    expect(screen.getByText('পি-ওয়ে মালামাল ব্যবস্থাপনা পদ্ধতি')).toBeInTheDocument();
    const side = screen.getByRole('complementary', { name: 'প্রধান মেনু' });
    expect(within(side).getByText('দৈনন্দিন কাজ')).toBeInTheDocument();
    expect(within(side).getByRole('link', { name: 'ড্যাশবোর্ড' })).toBeInTheDocument();
    expect(await screen.findByText('Rahim Uddin')).toBeInTheDocument();
    expect(screen.getByText('Store Keeper')).toBeInTheDocument();
    expect(screen.getByText('page body')).toBeInTheDocument();
  });

  it('shows the person in the language of the screen and names the browser tab', async () => {
    server.use(
      http.get('*/api/v1/br/me/scope/', () =>
        HttpResponse.json({
          offices: [],
          roles: [],
          person: { name_bn: 'রহিম উদ্দিন', name_en: 'Rahim Uddin' },
        }),
      ),
    );
    const user = userEvent.setup();
    shell();
    expect(await screen.findByText('রহিম উদ্দিন')).toBeInTheDocument();
    expect(document.title).toBe('পি-ওয়ে মালামাল ব্যবস্থাপনা পদ্ধতি');
    await user.click(screen.getByRole('button', { name: 'EN' }));
    expect(await screen.findByText('Rahim Uddin')).toBeInTheDocument();
    expect(document.title).toBe('P-Way Material Management System');
  });

  it('switches every shell string with the বাংলা/EN switch', async () => {
    const user = userEvent.setup();
    shell();
    await user.click(screen.getByRole('button', { name: 'EN' }));
    expect(await screen.findByText('P-Way Material Management System')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Dashboard' })).toBeInTheDocument();
    expect(screen.getByText('Daily work')).toBeInTheDocument();
  });

  it('shows the placeholder, not a broken image, when the logo is missing', async () => {
    shell();
    const img = screen.getByTestId('br-logo');
    fireEvent.error(img);
    expect(await screen.findByRole('img', { name: 'লোগো' })).toBeInTheDocument();
    expect(screen.queryByTestId('br-logo')).toBeNull();
  });

  it('changes the text size with A-/A/A+ and remembers it', async () => {
    const user = userEvent.setup();
    const { unmount } = shell();
    const root = () => document.querySelector('.br-shell') as HTMLElement;
    expect(root().style.getPropertyValue('--fs')).toBe('15px');
    await user.click(screen.getByRole('button', { name: 'বড়' }));
    await user.click(screen.getByRole('button', { name: 'বড়' }));
    expect(root().style.getPropertyValue('--fs')).toBe('17px');
    unmount();
    shell();
    expect(root().style.getPropertyValue('--fs')).toBe('17px');
    await user.click(screen.getByRole('button', { name: 'স্বাভাবিক' }));
    expect(root().style.getPropertyValue('--fs')).toBe('15px');
  });

  it('shows no demo strip, even in demo mode', async () => {
    shell(true);
    await screen.findByRole('navigation');
    expect(screen.queryByTestId('demo-bar')).toBeNull();
    expect(screen.queryByText(/demo environment|ডেমো পরিবেশ/i)).toBeNull();
  });
});

describe('formatShellDate', () => {
  it('writes the date in Bangla digits for bn and ASCII for en, in Asia/Dhaka', () => {
    const d = new Date('2026-12-21T20:00:00Z'); // 22 Dec 02:00 in Dhaka
    expect(formatShellDate(d, 'bn')).toMatch(/২২/);
    expect(formatShellDate(d, 'en')).toMatch(/22/);
  });

  it('shows how many approvals wait on the Approvals entry', async () => {
    server.use(
      http.get('*/api/v1/br/approvals/inbox/', () =>
        HttpResponse.json({
          count: 0,
          next: null,
          previous: null,
          results: [],
          counts: { a: 2, b: 1 },
        }),
      ),
    );
    shell();
    const badge = await screen.findByText('3', { selector: '.br-nav-badge' });
    expect(badge.closest('a')).toHaveAttribute('data-nav', 'approvals');
  });

  it('asks for one code per sign-in: a correct code does not ask for another', async () => {
    let sends = 0;
    let inside = false;
    shell(
      false,
      http.get('*/api/v1/me/', () =>
        inside
          ? HttpResponse.json(me)
          : HttpResponse.json(
              { error: { code: 'otp_required', message: 'code', details: [] } },
              { status: 403 },
            ),
      ),
      http.post('*/api/v1/br/otp/send/', () => {
        sends += 1;
        return HttpResponse.json({
          challenge_id: 'c1',
          channel: 'email',
          masked_target: 's***@pway.example',
          resend_after: 60,
        });
      }),
      http.post('*/api/v1/br/otp/verify/', () => {
        inside = true;
        return HttpResponse.json({ verified: true });
      }),
    );
    const user = userEvent.setup();
    await user.click((await screen.findAllByRole('textbox'))[0]!);
    await user.keyboard('123456');
    expect(await screen.findByText('Rahim Uddin')).toBeInTheDocument();
    await act(() => new Promise((done) => setTimeout(done, 50)));
    expect(sends).toBe(1);
  });
});
