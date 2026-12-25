import { formatMonth, formatDay, todayInDhaka } from './date';

it('takes the day in Dhaka, not the UTC day', () => {
  expect(todayInDhaka(new Date('2026-12-24T20:30:00Z'))).toBe('2026-12-25');
  expect(formatDay('2026-12-24T20:30:00Z', 'en')).toBe('25/12/2026');
  expect(formatDay('2026-12-24', 'bn')).toBe('২৪/১২/২০২৬');
});

it('writes a month in words', () => {
  expect(formatMonth('2026-11', 'en')).toBe('November 2026');
  expect(formatMonth('2026-11', 'bn')).toBe('নভেম্বর ২০২৬');
  expect(formatMonth('', 'en')).toBe('');
});
