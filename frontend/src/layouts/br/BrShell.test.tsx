import { act, fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { theme } from 'antd';
import { http, HttpResponse } from 'msw';
import { Route, Routes } from 'react-router';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { BrShell } from './BrShell';

vi.mock('@/auth/AuthProvider', () => ({
  useAuth: () => ({
    signOut: vi.fn(),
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

/** A page that says how big the text of Ant Design is. */
function Page() {
  return (
    <p>
      {'page body'} <i data-testid="ant-size">{theme.useToken().token.fontSize}</i>
    </p>
  );
}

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
        <Route path="/page" element={<Page />} />
      </Route>
    </Routes>,
    '/page', // not '/': the BR home redirects to the dashboard
  );
}

beforeEach(async () => {
  window.localStorage.clear();
  await act(() => i18n.changeLanguage('bn'));
});

/** Text size, language and sign-out are behind the name. */
async function openPerson(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByTestId('user-menu'));
  return within(await screen.findByRole('group', { name: /^(ব্যবহারকারী|User)$/ }));
}
const scopeOf = (body: object) =>
  http.get('*/api/v1/br/me/scope/', () =>
    HttpResponse.json({ offices: [], roles: [], person: null, ...body }),
  );

describe('BrShell', () => {
  it('draws the blue bar and the row of words in Bangla, with no sidebar', async () => {
    shell();
    expect(screen.getByText('পি-ওয়ে মালামাল ব্যবস্থাপনা')).toBeInTheDocument();
    const row = screen.getByRole('navigation', { name: 'প্রধান মেনু' });
    expect(within(row).getByRole('link', { name: 'হোম' })).toHaveAttribute('data-nav', 'dashboard');
    expect(screen.queryByRole('complementary')).toBeNull();
    expect(await screen.findByText('Rahim Uddin')).toBeInTheDocument();
    expect(screen.getByText('Store Keeper')).toBeInTheDocument();
    expect(screen.getByText('page body')).toBeInTheDocument();
  });

  it('names the office of the person under the system name, and the railway for a person of none', async () => {
    const office = { office_name_bn: 'SSAE/WAY-কুমিল্লা', office_name_en: 'SSAE/WAY-Cumilla' };
    const role = { code: 'SK-CML', name_bn: 'স্টোর কিপার', name_en: 'Store Keeper', post: 'SK' };
    const { unmount } = shell(
      false,
      scopeOf({ roles: [{ ...role, office: 'SSAE/WAY-CML', ...office }] }),
    );
    expect(await screen.findByText('SSAE/WAY-কুমিল্লা')).toBeInTheDocument();
    unmount();
    shell(false, scopeOf({}));
    expect(await screen.findByText('বাংলাদেশ রেলওয়ে', { selector: '.br-office' })).toBeVisible();
  });

  it('shows the person in the language of the screen and names the browser tab', async () => {
    const user = userEvent.setup();
    shell(false, scopeOf({ person: { name_bn: 'রহিম উদ্দিন', name_en: 'Rahim Uddin' } }));
    expect(await screen.findByText('রহিম উদ্দিন')).toBeInTheDocument();
    expect(document.title).toBe('পি-ওয়ে মালামাল ব্যবস্থাপনা');
    await user.click((await openPerson(user)).getByRole('button', { name: 'EN' }));
    expect(await screen.findByText('Rahim Uddin')).toBeInTheDocument();
    expect(document.title).toBe('P-Way Material Management');
    expect(screen.getByText('Home', { selector: '[data-nav]' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sign out' })).toBeInTheDocument();
  });

  it('shows the placeholder, not a broken image, when the logo is missing', async () => {
    shell();
    fireEvent.error(screen.getByTestId('br-logo'));
    expect(await screen.findByRole('img', { name: 'লোগো' })).toBeInTheDocument();
    expect(screen.queryByTestId('br-logo')).toBeNull();
  });

  it('changes the text size with A-/A/A+ and remembers it', async () => {
    const user = userEvent.setup();
    const { unmount } = shell();
    const size = () =>
      (document.querySelector('.br-shell') as HTMLElement).style.getPropertyValue('--fs');
    expect(size()).toBe('15px');
    const menu = await openPerson(user);
    await user.click(menu.getByRole('button', { name: 'বড়' }));
    await user.click(menu.getByRole('button', { name: 'বড়' }));
    expect(size()).toBe('17px');
    expect(screen.getByTestId('ant-size')).toHaveTextContent('17');
    unmount();
    shell();
    expect(size()).toBe('17px');
    await user.click((await openPerson(user)).getByRole('button', { name: 'স্বাভাবিক' }));
    expect(size()).toBe('15px');
  });

  it('opens the menu of the person with the keyboard and closes it with Escape', async () => {
    const user = userEvent.setup();
    shell();
    screen.getByTestId('user-menu').focus();
    await user.keyboard('{Enter}');
    expect(screen.getByTestId('user-menu')).toHaveAttribute('aria-expanded', 'true');
    (await screen.findByRole('button', { name: 'বড়' })).focus();
    await user.keyboard('{Escape}');
    expect(screen.getByTestId('user-menu')).toHaveAttribute('aria-expanded', 'false');
    expect(screen.getByTestId('user-menu')).toHaveFocus();
  });

  it('keeps the pages without an own word behind "More" and "Master settings"', async () => {
    const user = userEvent.setup();
    const admin = { ...me, is_super_admin: true };
    shell(
      false,
      http.get('*/api/v1/me/', () => HttpResponse.json(admin)),
    );
    await user.click(await screen.findByRole('button', { name: 'মাস্টার সেটিংস' }));
    expect(await screen.findByRole('menuitem', { name: 'স্টোর সেটিংস' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'আরও' }));
    expect(await screen.findByRole('menuitem', { name: 'স্মারক রেজিস্টার' })).toBeInTheDocument();
  });

  it('shows how many approvals wait on the Approvals word', async () => {
    shell(
      false,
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
    const badge = await screen.findByText('৩', { selector: '.br-nav-badge' });
    expect(badge.closest('a')).toHaveAttribute('data-nav', 'approvals');
  });

  it('shows no demo strip, even in demo mode', async () => {
    shell(true);
    await screen.findByRole('navigation');
    expect(screen.queryByTestId('demo-bar')).toBeNull();
    expect(screen.queryByText(/demo environment|ডেমো পরিবেশ/i)).toBeNull();
  });
});
