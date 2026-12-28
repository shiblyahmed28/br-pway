import { formatMoney, formatQty, multiplyDecimals, roundDecimal } from './decimal';

describe('decimal strings', () => {
  it('group the Bangladeshi way, keep every digit and follow the language', () => {
    expect(formatMoney('1847350.000000', 'en')).toBe('৳18,47,350.00');
    expect(formatMoney('1847350', 'bn')).toBe('৳১৮,৪৭,৩৫০.০০');
    expect(formatMoney('-0.005', 'en')).toBe('-৳0.01');
    expect(formatQty('123456789012.345600', 'en')).toBe('1,23,45,67,89,012.3456');
    expect(formatQty('-1500.000000', 'bn')).toBe('-১,৫০০');
    expect(roundDecimal('999999999999999.995', 2)).toBe('1000000000000000.00');
    expect(multiplyDecimals('3', '0.1')).toBe('0.300000');
    expect(multiplyDecimals('x', '2')).toBeNull();
  });
});
