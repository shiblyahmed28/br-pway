import { act, screen, waitFor } from '@testing-library/react';
import { HttpResponse, http } from 'msw';
import { useMe } from '@/api/me';
import i18n, { setLanguage } from '@/i18n';
import { PREF, writePref } from '@/prefs/storage';
import { meFixture, serveMe } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { PreferencesSync } from './PreferencesSync';

/** The preferences, and a mark once the person is known. */
function Shell() {
  const me = useMe();
  return (
    <>
      <PreferencesSync />
      {me.data && <p>{'known'}</p>}
    </>
  );
}
const shell = () => renderApp(<Shell />);

function listen() {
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
  return saved;
}

beforeEach(async () => {
  window.localStorage.clear();
  await act(() => i18n.changeLanguage('en'));
});

describe('the language follows the user', () => {
  it('first sign-in on a browser sends the language chosen there to the server, and nothing of a theme', async () => {
    writePref(PREF.language, 'bn');
    const saved = listen();
    shell();
    await waitFor(() => expect(saved).toEqual([{ language: 'bn' }]));
  });

  it('on a browser the user signed in to before, the server wins', async () => {
    writePref(`${PREF.synced}:u1`, '1');
    writePref(PREF.language, 'en');
    serveMe(meFixture({ preferences: { ...meFixture().preferences, language: 'bn' } }));
    shell();
    await waitFor(() => expect(document.documentElement.lang).toBe('bn'));
  });

  // BUG-002: a brand-new browser (nothing stored) signing in for the first time kept the default.
  it('a brand-new browser with nothing stored adopts the server’s language on first sign-in', async () => {
    serveMe(meFixture({ preferences: { ...meFixture().preferences, language: 'bn' } }));
    shell();
    await waitFor(() => expect(document.documentElement.lang).toBe('bn'));
  });

  it('saves a change of language made in this browser', async () => {
    writePref(`${PREF.synced}:u1`, '1');
    const saved = listen();
    shell();
    await screen.findByText('known');
    act(() => setLanguage('bn'));
    await waitFor(() => expect(saved).toContainEqual({ language: 'bn' }));
  });
});
