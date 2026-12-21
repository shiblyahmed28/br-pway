import { beforeEach, describe, expect, it } from 'vitest';
import { clampSize, loadTextSize, saveTextSize } from './textSize';

beforeEach(() => window.localStorage.clear());

describe('text size', () => {
  it('defaults to 15', () => expect(loadTextSize()).toBe(15));
  it('clamps to 13–19', () => {
    expect(clampSize(10)).toBe(13);
    expect(clampSize(30)).toBe(19);
  });
  it('survives a reload', () => {
    saveTextSize(17);
    expect(loadTextSize()).toBe(17);
  });
  it('ignores junk', () => {
    window.localStorage.setItem('br-fs', 'abc');
    expect(loadTextSize()).toBe(15);
  });
});
