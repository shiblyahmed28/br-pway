import { describe, expect, it } from 'vitest';
import { formatDay } from './date';
import { formatAmount, formatNumber, formatTaka } from './format';

describe('formatNumber', () => {
  it('uses Bangla digits in Bangla', () => expect(formatNumber(1847350, 'bn')).toBe('১৮,৪৭,৩৫০'));
  it('uses ASCII digits in English with lakh grouping', () =>
    expect(formatNumber(1847350, 'en')).toBe('18,47,350'));
  it('keeps fractions', () => expect(formatNumber(1234.5, 'en', 2)).toBe('1,234.50'));
  it('handles small and negative numbers', () => {
    expect(formatNumber(7, 'bn')).toBe('৭');
    expect(formatNumber(-1500, 'en')).toBe('-1,500');
  });
});

describe('formatTaka', () => {
  it('shows crore in Bangla', () => expect(formatTaka(71_900_000, 'bn')).toBe('৳ ৭.১৯ কোটি'));
  it('shows crore in English', () => expect(formatTaka(71_900_000, 'en')).toBe('BDT 7.19 Cr'));
  it('leaves the currency out for a scale', () => {
    expect(formatAmount(38_839_272, 'en')).toBe('3.88 Cr');
    expect(formatAmount(-250_000, 'bn')).toBe('-২.৫ লক্ষ');
  });
  it('shows lakh', () => expect(formatTaka(250_000, 'en')).toBe('BDT 2.5 Lakh'));
  it('shows the full amount below one lakh', () =>
    expect(formatTaka(45_250, 'bn')).toBe('৳ ৪৫,২৫০'));
  it('handles negatives', () => expect(formatTaka(-45_250, 'en')).toBe('-BDT 45,250'));
});

describe('formatDay', () => {
  it('writes day first, in the digits of the language and the day of Dhaka', () => {
    expect(formatDay('2026-12-24T20:00:00Z', 'en')).toBe('25/12/2026');
    expect(formatDay('2026-12-24T20:00:00Z', 'bn')).toBe('২৫/১২/২০২৬');
    expect(formatDay(null, 'en')).toBe('');
  });
});
