import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import { registerBrStoreStrings } from './i18n';
import MemoRegisterPage from './MemoRegisterPage';
import { MemoSection } from './MemoSection';

registerBrStoreStrings();

const HEAD = [
  { name: 'ministry', length: 2 },
  { name: 'department', length: 2 },
  { name: 'area', length: 4 },
  { name: 'office', length: 3 },
];
const TAIL = [
  { name: 'subject', length: 2 },
  { name: 'serial', length: 3 },
  { name: 'year', length: 2 },
];
const PARTS = {
  ministry: '54',
  department: '01',
  area: '0000',
  office: '207',
  subject: '53',
  serial: '003',
  year: '23',
};
const NUMBER = {
  id: 'n1',
  kind: 'MAIN',
  digits: 18,
  text: '54.01.0000.207.53.003.23',
  parts: PARTS,
  valid_from: '2026-01-01',
  state: 'IN_FORCE',
  reason: 'first',
  removable: true,
};
const OVERVIEW = {
  formats: { '18': [...HEAD, ...TAIL], '22': [...HEAD, { name: 'branch', length: 3 }, ...TAIL] },
  kinds: ['MAIN', 'CHALLAN'],
  today: '2026-12-31',
  stores: [
    { key: 'SSAE/WAY-TNG', name_bn: 'টঙ্গী', name_en: 'Tongi', numbers: [NUMBER] },
    { key: 'SSAE/WAY-NEW', name_bn: 'নতুন', name_en: 'New store', numbers: [] },
  ],
};
const ENTRY = {
  id: 'e1',
  number: '54.01.0000.207.53.003.23.4',
  year: 2026,
  kind: 'CHALLAN',
  date: '2026-12-30',
  office: 'SSAE/WAY-TNG',
  office_name_bn: 'টঙ্গী',
  office_name_en: 'Tongi',
  receiver_bn: 'রহিম',
  receiver_en: 'Rahim',
  state: 'CANCELLED',
  cancel_reason: 'রিভার্স: wrong item',
  cancel_reason_en: 'Reversed: wrong item',
  link: '',
};

afterEach(() => act(() => i18n.changeLanguage('en')));

test('a store without a number gets one: parts, preview in Bangla, then save', async () => {
  await act(() => i18n.changeLanguage('en'));
  const saved: unknown[] = [];
  server.use(
    http.get('*/store-settings/memo/', () => HttpResponse.json(OVERVIEW)),
    http.post('*/store-settings/memo/', async ({ request }) => {
      const body = await request.json();
      if (new URL(request.url).searchParams.get('check') === '1')
        return HttpResponse.json({ text: 'x', preview_bn: '৫৪.০১.০০০০.৩০১.৫৩.০০৩.২৩.১' });
      saved.push(body);
      return HttpResponse.json({ id: 'n2' }, { status: 201 });
    }),
  );
  renderApp(<MemoSection />);
  expect(await screen.findByText('No number yet')).toBeInTheDocument();
  expect(screen.getByText(NUMBER.text)).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Set number SSAE/WAY-NEW' }));
  const box = await screen.findByRole('dialog');
  const preview = within(box).getByRole('button', { name: 'Preview' });
  const save = within(box).getByRole('button', { name: 'Save' });
  expect(preview).toBeDisabled();
  const labels = [
    'Ministry',
    'Department',
    'Area code',
    'Office',
    'Subject',
    'File serial',
    'Year file opened',
  ];
  const values = ['54', '01', '0000', '৩০১', '53', '003', '23']; // Bangla digits are fine
  for (const [i, label] of labels.entries())
    await userEvent.type(within(box).getByLabelText(label), values[i]!);
  await userEvent.type(within(box).getByLabelText('Reason'), 'from BR');
  expect(save).toBeDisabled(); // not before it was looked at
  await userEvent.click(preview);
  expect(await within(box).findByText('৫৪.০১.০০০০.৩০১.৫৩.০০৩.২৩.১')).toBeInTheDocument();
  await userEvent.click(save);
  await waitFor(() => expect(saved).toHaveLength(1));
  expect(saved[0]).toEqual({
    office: 'SSAE/WAY-NEW',
    kind: 'MAIN',
    digits: 18,
    parts: { ...PARTS, office: '301' },
    valid_from: '2026-12-31',
    reason: 'from BR',
  });
});

test('the register shows numbers in the digits of the language and asks the server to filter', async () => {
  const asked: string[] = [];
  server.use(
    http.get('*/memo-register/', ({ request }) => {
      asked.push(new URL(request.url).search);
      return HttpResponse.json({ count: 1, next: null, previous: null, results: [ENTRY] });
    }),
  );
  await act(() => i18n.changeLanguage('bn'));
  renderApp(<MemoRegisterPage />);
  expect(await screen.findByText('৫৪.০১.০০০০.২০৭.৫৩.০০৩.২৩.৪')).toBeInTheDocument();
  expect(screen.getByText('রহিম')).toBeInTheDocument();
  expect(screen.getByText('রিভার্স: wrong item')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /কাগজ দেখুন/ })).toBeNull(); // no print of its own
  await userEvent.type(screen.getByLabelText('নম্বর বা প্রাপক খুঁজুন'), 'রহিম{Enter}');
  await waitFor(() => expect(asked.some((q) => q.includes('q='))).toBe(true));
  await act(() => i18n.changeLanguage('en'));
  expect(await screen.findByText('Reversed: wrong item')).toBeInTheDocument(); // BUG-234
});
