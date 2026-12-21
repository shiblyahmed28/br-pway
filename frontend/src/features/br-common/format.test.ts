import { describe, expect, it } from 'vitest';
import { formatNumber, formatTaka } from './format';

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
  it('shows lakh', () => expect(formatTaka(250_000, 'en')).toBe('BDT 2.5 Lakh'));
  it('shows the full amount below one lakh', () =>
    expect(formatTaka(45_250, 'bn')).toBe('৳ ৪৫,২৫০'));
  it('handles negatives', () => expect(formatTaka(-45_250, 'en')).toBe('-BDT 45,250'));
});
