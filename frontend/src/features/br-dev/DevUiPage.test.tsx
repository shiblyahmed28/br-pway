import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { act } from 'react';
import i18n from '@/i18n';
import { renderPages } from '@/test/render';
import { server } from '@/test/server';

const serve = (debug: boolean) =>
  server.use(
    http.get('*/api/v1/br/config/', () =>
      HttpResponse.json({ demo_mode: false, default_lang: 'bn', logo_url: '', debug }),
    ),
  );

it('shows every shared part in debug mode, and the keyboard reaches each of them', async () => {
  await act(() => i18n.changeLanguage('en'));
  serve(true);
  const user = userEvent.setup();
  renderPages('/dev/ui');
  await screen.findByRole('heading', { name: 'Design parts' }, { timeout: 10_000 });
  for (const part of [
    'Buttons',
    'State dots',
    'Steps of a paper',
    'Tabs',
    'Line chart',
    'Paired bars',
  ])
    expect(screen.getByRole('heading', { name: part })).toBeInTheDocument();

  const reached = new Set<Element>();
  for (let i = 0; i < 90; i++) {
    await user.tab();
    if (document.activeElement && document.activeElement !== document.body)
      reached.add(document.activeElement);
  }
  const controls = [...document.querySelectorAll('main, body')]
    .flatMap((x) => [
      ...x.querySelectorAll('button, input, tr[tabindex], [role="tab"][aria-selected="true"]'),
    ])
    .filter((x) => getComputedStyle(x).visibility !== 'hidden')
    .filter((x) => !(x as HTMLInputElement).disabled && x.getAttribute('tabindex') !== '-1')
    .filter((x) => (x as HTMLInputElement).type !== 'radio'); // one stop for the group, arrows inside
  expect(
    controls
      .filter((x) => !reached.has(x))
      .map((x) => x.outerHTML.slice(0, 150))
      .join('\n'),
  ).toBe('');
}, 60_000); // ninety steps of Tab through the whole page

it('is not there outside debug mode', async () => {
  serve(false);
  renderPages('/dev/ui');
  expect(await screen.findByText(/Page not found|পাতাটি পাওয়া যায়নি/)).toBeInTheDocument();
  expect(screen.queryByText(/Design parts|নকশার অংশ/)).toBeNull();
});
