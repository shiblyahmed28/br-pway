import { localizeDigits } from '@/i18n/digits';

const CRORE = 10_000_000;
const LAKH = 100_000;

function trim(n: number, digits: number): string {
  return n.toFixed(digits).replace(/\.?0+$/, '');
}

/** Number with Bangla digits in Bangla, ASCII digits otherwise. Lakh/crore grouping (18,47,350). */
export function formatNumber(n: number, lang: string, fractionDigits = 0): string {
  const fixed = Math.abs(n).toFixed(fractionDigits);
  const [int = '0', frac] = fixed.split('.');
  const head =
    int.length > 3
      ? int.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ',') + ',' + int.slice(-3)
      : int;
  const sign = n < 0 && Number(fixed) !== 0 ? '-' : '';
  return localizeDigits(`${sign}${head}${frac ? `.${frac}` : ''}`, lang);
}

/** An amount in lakh or crore without the currency (৭.১৯ কোটি / 7.19 Cr), for a scale whose title names it. */
export function formatAmount(n: number, lang: string): string {
  const bn = lang === 'bn';
  const abs = Math.abs(n);
  const sign = n < 0 ? '-' : '';
  if (abs >= CRORE)
    return `${sign}${localizeDigits(trim(abs / CRORE, 2), lang)} ${bn ? 'কোটি' : 'Cr'}`;
  if (abs >= LAKH)
    return `${sign}${localizeDigits(trim(abs / LAKH, 2), lang)} ${bn ? 'লক্ষ' : 'Lakh'}`;
  return `${sign}${formatNumber(abs, lang)}`;
}

/** BDT with lakh/crore units: ৳ ৭.১৯ কোটি / BDT 7.19 Cr; below one lakh the full grouped amount. */
export function formatTaka(n: number, lang: string): string {
  return `${n < 0 ? '-' : ''}${lang === 'bn' ? '৳ ' : 'BDT '}${formatAmount(Math.abs(n), lang)}`;
}
