import { localizeDigits } from '@/i18n/digits';

/** A day as BR writes it, dd/mm/yyyy in Asia/Dhaka, with the digits of the language. */
export function formatDay(value: string | null | undefined, language: string): string {
  if (!value) return '';
  return new Intl.DateTimeFormat(language === 'bn' ? 'bn-BD' : 'en-GB', {
    timeZone: 'Asia/Dhaka',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(new Date(value));
}

/** Today in Asia/Dhaka as `YYYY-MM-DD`, for date inputs. The UTC date is still yesterday until 6 in the morning. */
export const todayInDhaka = (now: Date = new Date()): string =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(now);

/** A `YYYY-MM` month in words: "November 2026", "নভেম্বর ২০২৬". */
export function formatMonth(ym: string, language: string): string {
  if (!/^\d{4}-\d{2}$/.test(ym)) return ym;
  const at = new Date(`${ym}-15T00:00:00Z`);
  const locale = language === 'bn' ? 'bn-BD' : 'en-GB';
  const part = (o: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(locale, { timeZone: 'Asia/Dhaka', ...o }).format(at);
  return `${part({ month: 'long' })} ${localizeDigits(ym.slice(0, 4), language)}`;
}
