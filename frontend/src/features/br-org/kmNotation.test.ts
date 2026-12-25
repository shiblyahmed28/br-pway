import { describe, expect, it } from 'vitest';
import { formatKm, parseKm } from './kmNotation';

describe('km notation', () => {
  it('shows km plus post and keeps other decimals', () => {
    expect(formatKm('298.100')).toBe('298/1');
    expect(formatKm('298.000')).toBe('298/0');
    expect(formatKm('298.150')).toBe('298.150');
    expect(formatKm(null)).toBe('');
  });
  it('reads either form back to the stored decimal', () => {
    expect(parseKm('298/1')).toBe('298.100');
    expect(parseKm(' 12 / 9 ')).toBe('12.900');
    expect(parseKm('298.100')).toBe('298.100');
    expect(parseKm('২৯৮/১')).toBe('298.100');
    expect(parseKm('')).toBe('');
    expect(parseKm('abc')).toBe('abc');
  });
});
