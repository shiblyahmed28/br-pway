import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { HttpResponse, http } from 'msw';
import { PREF, writePref } from '@/prefs/storage';
import { meFixture, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { useMe } from '@/api/me';
import { useTheme } from '@/theme/ThemeProvider';
import { PreferencesSync } from './PreferencesSync';

/** The preferences, and a button that changes the theme once the person is known. */
function Shell() {
  const me = useMe();
  const { setThemeId } = useTheme();
  return (
    <>
      <PreferencesSync />
      {me.data && <button onClick={() => setThemeId('green')}>{'Green'}</button>}
    </>
  );
}
const shell = () => renderApp(<Shell />);

describe('preferences follow the user', () => {
  it('first sign-in on a browser sends the browser’s theme, language and colour to the server', async () => {
    writePref(PREF.theme, 'green');
    writePref(PREF.language, 'bn');
    const saved: object[] = [];
    const me = meFixture();
    server.use(
      http.get('*/api/v1/me/', () => HttpResponse.json(me)),
      http.patch('*/api/v1/me/preferences/', async ({ request }) => {
        const body = (await request.json()) as object;
        saved.push(body);
        return HttpResponse.json({ ...me.preferences, ...body });
      }),
    );
    shell();
    await waitFor(() => expect(saved.length).toBeGreaterThan(0));
    expect(saved[0]).toMatchObject({ theme: 'green', language: 'bn' });
  });

  it('on another browser the server’s preferences win', async () => {
    window.localStorage.clear();
    writePref(`${PREF.synced}:u1`, '1'); // this browser has signed this user in before
    writePref(PREF.theme, 'classic');
    serveMe(
      meFixture({
        preferences: {
          ...meFixture().preferences,
          theme: 'dark',
          language: 'bn',
          primary_color: '#2E7D32',
        },
      }),
    );
    shell();
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe('dark'));
    await waitFor(() => expect(document.documentElement.lang).toBe('bn'));
  });

  // BUG-002: a brand-new browser (nothing stored) signing in for the first time kept the default theme.
  it('a brand-new browser with nothing stored adopts the server’s preferences on first sign-in', async () => {
    window.localStorage.clear();
    serveMe(
      meFixture({ preferences: { ...meFixture().preferences, theme: 'green', language: 'bn' } }),
    );
    shell();
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe('green'));
    await waitFor(() => expect(document.documentElement.lang).toBe('bn'));
  });

  it('saves a theme change made in this browser', async () => {
    const saved: object[] = [];
    const me = meFixture();
    writePref(`${PREF.synced}:u1`, '1');
    server.use(
      http.get('*/api/v1/me/', () => HttpResponse.json(me)),
      http.patch('*/api/v1/me/preferences/', async ({ request }) => {
        const body = (await request.json()) as object;
        saved.push(body);
        return HttpResponse.json({ ...me.preferences, ...body });
      }),
    );
    shell();
    await userEvent.click(await screen.findByRole('button', { name: 'Green' }));
    await waitFor(() => expect(saved).toContainEqual({ theme: 'green' }));
  });
});
