import { act, screen } from '@testing-library/react';
import i18n from '@/i18n';
import bn from '@/i18n/bn/br-help.json';
import en from '@/i18n/en/br-help.json';
import { renderApp } from '@/test/render';
import { meFixture, perm, serveMe } from '@/test/fixtures';
import HelpPage, { HELP_TOPICS } from './HelpPage';

type Guides = Record<string, { title: string; steps: string[] }>;

it('has the same steps in both languages for every topic', () => {
  for (const { key } of HELP_TOPICS) {
    expect((bn.topic as Guides)[key]?.steps.length).toBe((en.topic as Guides)[key]?.steps.length);
  }
  expect(Object.keys(bn.topic).sort()).toEqual(HELP_TOPICS.map((x) => x.key).sort());
});

it('shows only the guides of the work the person may do', async () => {
  await act(() => i18n.changeLanguage('en'));
  serveMe(meFixture({ permissions: [perm('br.store.issue')] }));
  renderApp(<HelpPage />);
  expect(await screen.findByRole('article', { name: 'Direct stock out' })).toBeInTheDocument();
  expect(screen.getByRole('article', { name: 'Approvals' })).toBeInTheDocument();
  expect(screen.queryByRole('article', { name: 'Physical audit' })).not.toBeInTheDocument();
});
