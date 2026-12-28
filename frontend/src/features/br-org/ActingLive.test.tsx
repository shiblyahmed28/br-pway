import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { ActingRow } from '@/api/brActing';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { ActingPage } from './ActingPage';
import { GoLivePanel } from './GoLivePanel';
import { registerBrOrgStrings } from './i18n';

registerBrOrgStrings();

const row: ActingRow = {
  id: 'a1',
  office: 'SSAE/WAY-RB',
  office_name_bn: 'SSAE/WAY-রাজবাড়ী',
  office_name_en: 'SSAE/WAY-Rajbari',
  post: 'SSAE',
  person_bn: 'সেলিম',
  person_en: 'Selim',
  absent_bn: 'করিম',
  absent_en: 'Karim',
  starts_on: '2026-12-28',
  ends_on: '2026-12-31',
  reason: 'Leave',
  ended_at: null,
  state: 'NOW',
  may_end: true,
};
const options = {
  posts: [
    {
      office: 'SSAE/WAY-RB',
      office_name_bn: 'SSAE/WAY-রাজবাড়ী',
      office_name_en: 'SSAE/WAY-Rajbari',
      post: 'SSAE',
    },
  ],
  people: [
    {
      id: 'u1',
      name_bn: 'সেলিম',
      name_en: 'Selim',
      designation_bn: 'এসএসএই',
      designation_en: 'SSAE/Way',
      office_name_bn: 'SSAE/WAY-কুষ্টিয়া',
      office_name_en: 'SSAE/WAY-Kushtia',
    },
  ],
};

beforeEach(async () => {
  await act(() => i18n.changeLanguage('en'));
});

const serve = (rows: ActingRow[], offered = options) =>
  server.use(
    http.get('*/api/v1/br/acting/', () => HttpResponse.json(rows)),
    http.get('*/api/v1/br/acting/options/', () => HttpResponse.json(offered)),
  );

describe('ActingPage', () => {
  it('shows who acts for whom and ends it', async () => {
    let ended = false;
    serve([row]);
    server.use(
      http.post('*/api/v1/br/acting/a1/end/', () => {
        ended = true;
        return HttpResponse.json({ ...row, state: 'OVER', may_end: false });
      }),
    );
    renderApp(<ActingPage />);
    expect(await screen.findByText('SSAE, SSAE/WAY-Rajbari')).toBeInTheDocument();
    expect(screen.getByText('Selim')).toBeInTheDocument();
    expect(screen.getByText('Karim')).toBeInTheDocument();
    expect(screen.getByText('Acting now')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'End now' }));
    await userEvent.click((await screen.findAllByRole('button', { name: 'End now' })).at(-1)!);
    await waitFor(() => expect(ended).toBe(true));
  });

  it('names a person for the chosen days and refuses a last day before the first', async () => {
    let sent: unknown;
    serve([]);
    server.use(
      http.post('*/api/v1/br/acting/', async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(row, { status: 201 });
      }),
    );
    const user = userEvent.setup();
    renderApp(<ActingPage />);
    await user.click(await screen.findByRole('button', { name: 'Name an acting person' }));
    await user.click(await screen.findByLabelText('Post'));
    await user.click(await screen.findByTitle('SSAE, SSAE/WAY-Rajbari'));
    await user.click(screen.getByLabelText('Acting person'));
    await user.click(await screen.findByTitle('Selim · SSAE/Way, SSAE/WAY-Kushtia'));
    await user.type(screen.getByLabelText('First day'), '2030-01-05');
    await user.type(screen.getByLabelText('Last day'), '2030-01-04');
    await user.type(screen.getByLabelText('Reason'), 'Leave');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByText('The last day is before the first day')).toBeInTheDocument();
    expect(sent).toBeUndefined();
    await user.clear(screen.getByLabelText('Last day'));
    await user.type(screen.getByLabelText('Last day'), '2030-01-08');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() =>
      expect(sent).toEqual({
        office: 'SSAE/WAY-RB',
        post: 'SSAE',
        person: 'u1',
        starts_on: '2030-01-05',
        ends_on: '2030-01-08',
        reason: 'Leave',
      }),
    );
  });

  it('offers no button to a person who may name nobody', async () => {
    serve([], { posts: [], people: [] });
    renderApp(<ActingPage />);
    expect(
      await screen.findByText('There is no post you can name somebody for.'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Name an acting person' })).toBeNull();
  });
});

describe('GoLivePanel', () => {
  const answer = (ok: boolean) => ({
    status: 'PREPARING',
    live_since: null,
    checks: [
      { code: 'in_charge', name_bn: 'ক', name_en: 'An SSAE with a valid mobile number', ok: true },
      { code: 'opening', name_bn: 'খ', name_en: 'Opening stock approved', ok },
    ],
  });

  it('names what is missing and keeps the button shut', async () => {
    server.use(
      http.get('*/api/v1/br/offices/SSAE/WAY-RB/live/', () => HttpResponse.json(answer(false))),
    );
    renderApp(<GoLivePanel officeKey="SSAE/WAY-RB" />);
    expect(await screen.findByText('Opening stock approved')).toBeInTheDocument();
    expect(screen.getByText('Missing')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Turn the store live' })).toBeDisabled();
  });

  it('turns a ready store live', async () => {
    let live = false;
    server.use(
      http.get('*/api/v1/br/offices/SSAE/WAY-RB/live/', () => HttpResponse.json(answer(true))),
      http.post('*/api/v1/br/offices/SSAE/WAY-RB/live/', () => {
        live = true;
        return HttpResponse.json({ ...answer(true), status: 'LIVE' });
      }),
    );
    renderApp(<GoLivePanel officeKey="SSAE/WAY-RB" />);
    await userEvent.click(await screen.findByRole('button', { name: 'Turn the store live' }));
    await userEvent.click(
      (await screen.findAllByRole('button', { name: 'Turn the store live' })).at(-1)!,
    );
    await waitFor(() => expect(live).toBe(true));
  });
});
