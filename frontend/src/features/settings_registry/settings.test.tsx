import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { HttpResponse, http } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { meFixture, page, perm, serveMe } from '@/test/fixtures';
import MasterSettingsPage from './MasterSettingsPage';
import NumberSeriesPage from './NumberSeriesPage';
import { applyTerminology } from './terminology';

const setting = (over = {}) => ({
  key: 'files.max_upload_mb',
  module: 'files',
  type: 'int',
  name_en: 'Largest attachment (MB)',
  name_bn: 'সবচেয়ে বড় সংযুক্তি (এমবি)',
  help_en: '',
  help_bn: '',
  levels: ['ORGANIZATION', 'SYSTEM'],
  choices: [],
  minimum: 1,
  maximum: 100,
  is_secret: false,
  has_value: true,
  value: 25,
  default: 25,
  source: 'DEFAULT',
  ...over,
});

const admin = () =>
  serveMe(
    meFixture({
      permissions: ['settings.config.view', 'settings.config.manage'].map((c) => perm(c)),
    }),
  );

/** Answers the box that asks why. */
const because = async (u: ReturnType<typeof userEvent.setup>, reason: string) => {
  const box = within(await screen.findByRole('dialog'));
  expect(box.getByRole('button', { name: 'Save' })).toBeDisabled(); // not without a reason
  await u.type(box.getByLabelText('Reason for the change'), reason);
  await u.click(box.getByRole('button', { name: 'Save' }));
};

describe('MasterSettingsPage', () => {
  it('saves at organization level and then shows the new source', async () => {
    admin();
    let current = setting();
    const sent: unknown[] = [];
    server.use(
      http.get('*/api/v1/settings/', () => HttpResponse.json([current])),
      http.put('*/api/v1/settings/files.max_upload_mb/', async ({ request }) => {
        const body = (await request.json()) as { value: number | null };
        sent.push(body);
        current =
          body.value === null ? setting() : setting({ value: body.value, source: 'ORGANIZATION' });
        return HttpResponse.json(current);
      }),
    );
    renderApp(<MasterSettingsPage />);
    const u = userEvent.setup();
    expect(await screen.findByText('Product default')).toBeInTheDocument();
    const field = await screen.findByRole('spinbutton', { name: 'Largest attachment (MB)' });
    await u.clear(field);
    await u.type(field, '40');
    await u.click(screen.getByRole('button', { name: 'Save' }));
    expect(sent).toEqual([]);
    await because(u, 'larger scans');
    expect(await screen.findByText('Set at Organization')).toBeInTheDocument();
    expect(sent).toEqual([{ level: 'ORGANIZATION', value: 40, reason: 'larger scans' }]);

    await u.click(screen.getByRole('button', { name: 'Reset to inherited' }));
    await because(u, 'as before');
    expect(await screen.findByText('Product default')).toBeInTheDocument();
    expect(sent[1]).toEqual({ level: 'ORGANIZATION', value: null, reason: 'as before' });
  });

  it('is read only without the manage permission', async () => {
    serveMe(meFixture({ permissions: [perm('settings.config.view')] }));
    server.use(http.get('*/api/v1/settings/', () => HttpResponse.json([setting()])));
    renderApp(<MasterSettingsPage />);
    expect(await screen.findByRole('spinbutton')).toBeDisabled();
  });

  it('a secret is write-only: the field starts empty and only says that a value is saved', async () => {
    admin();
    server.use(
      http.get('*/api/v1/settings/', () =>
        HttpResponse.json([
          setting({
            key: 'x.api_key',
            type: 'text',
            name_en: 'API key',
            is_secret: true,
            value: null,
          }),
        ]),
      ),
    );
    renderApp(<MasterSettingsPage />);
    const field = await screen.findByLabelText('API key');
    expect(field).toHaveAttribute('type', 'password');
    expect(field).toHaveValue('');
    await waitFor(() => expect(field).toHaveAttribute('placeholder', 'Saved. Type to replace it.'));
  });

  it('only the super admin may choose the system level', async () => {
    admin();
    server.use(http.get('*/api/v1/settings/', () => HttpResponse.json([setting()])));
    renderApp(<MasterSettingsPage />);
    await screen.findByText('Product default');
    expect(screen.queryByText('Whole system')).not.toBeInTheDocument();
  });

  it('shows an error state with a retry', async () => {
    admin();
    server.use(http.get('*/api/v1/settings/', () => new HttpResponse(null, { status: 500 })));
    renderApp(<MasterSettingsPage />);
    expect(await screen.findByText('The settings could not be loaded')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /retry|try again/i })).toBeInTheDocument();
  });
});

describe('NumberSeriesPage', () => {
  it('lists the series and shows the empty state when there are none', async () => {
    admin();
    server.use(http.get('*/api/v1/number-series/', () => HttpResponse.json(page([]))));
    renderApp(<NumberSeriesPage />);
    expect(await screen.findByText('No number series yet')).toBeInTheDocument();
  });

  it('creates a series', async () => {
    admin();
    let sent: unknown = null;
    server.use(
      http.get('*/api/v1/number-series/', () => HttpResponse.json(page([]))),
      http.post('*/api/v1/number-series/', async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json({}, { status: 201 });
      }),
    );
    renderApp(<NumberSeriesPage />);
    const u = userEvent.setup();
    await u.click(await screen.findByRole('button', { name: 'New series' }));
    const dialog = await screen.findByRole('dialog');
    await u.type(within(dialog).getByLabelText('Document type'), 'requisition');
    await u.type(within(dialog).getByLabelText('Prefix'), 'REQ');
    await u.click(within(dialog).getByRole('button', { name: 'Save' }));
    await waitFor(() =>
      expect(sent).toEqual({
        doc_type: 'requisition',
        prefix: 'REQ',
        pattern: '{PREFIX}-{YYYY}-{SEQ:6}',
        reset: 'FISCAL_YEAR',
        digits: 'latin',
      }),
    );
  });
});

describe('applyTerminology', () => {
  const enBefore = i18n.getFixedT('en')('settings:numbering.warehouse');
  const bnBefore = i18n.getFixedT('bn')('settings:numbering.warehouse');
  afterEach(() => applyTerminology(i18n, []));

  it('replaces an existing label in both languages and puts it back afterwards', () => {
    const term = {
      id: 't1',
      key: 'settings:numbering.warehouse',
      text_en: 'Stores',
      text_bn: 'ভান্ডার',
    };
    applyTerminology(i18n, [term]);
    expect(i18n.getFixedT('en')('settings:numbering.warehouse')).toBe('Stores');
    expect(i18n.getFixedT('bn')('settings:numbering.warehouse')).toBe('ভান্ডার');
    applyTerminology(i18n, []);
    expect(i18n.getFixedT('en')('settings:numbering.warehouse')).toBe(enBefore);
    expect(i18n.getFixedT('bn')('settings:numbering.warehouse')).toBe(bnBefore);
  });

  it('leaves a language alone when the override has no text for it, and ignores unknown labels', () => {
    applyTerminology(i18n, [
      { id: 't1', key: 'settings:numbering.warehouse', text_en: 'Stores', text_bn: '' },
      { id: 't2', key: 'settings:nope', text_en: 'X', text_bn: 'X' },
    ]);
    expect(i18n.getFixedT('bn')('settings:numbering.warehouse')).toBe(bnBefore);
    expect(i18n.exists('settings:nope')).toBe(false);
  });
});
