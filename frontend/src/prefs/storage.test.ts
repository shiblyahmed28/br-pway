import { PREF, readPref, writePref } from './storage';

describe('preferences storage', () => {
  it('round-trips a value', () => {
    writePref(PREF.language, 'bn');
    expect(readPref(PREF.language)).toBe('bn');
    writePref(PREF.language, null);
    expect(readPref(PREF.language)).toBeNull();
  });

  it('never throws when storage is blocked', () => {
    const spy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('blocked', 'SecurityError');
    });
    const set = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('full', 'QuotaExceededError');
    });
    expect(readPref(PREF.language)).toBeNull();
    expect(() => writePref(PREF.language, 'bn')).not.toThrow();
    spy.mockRestore();
    set.mockRestore();
  });
});
