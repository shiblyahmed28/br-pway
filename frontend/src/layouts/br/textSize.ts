import { BR_FONT_SIZE } from '@/theme/br/tokens';
import { readPref, writePref } from '@/prefs/storage';

export const TEXT_SIZE_KEY = 'br-fs';

export function clampSize(n: number): number {
  return Math.min(BR_FONT_SIZE.max, Math.max(BR_FONT_SIZE.min, Math.round(n)));
}

/** Saved text size (13–19 px), or 15. Reads through the guarded storage helper, so blocked storage is fine. */
export function loadTextSize(): number {
  const saved = Number(readPref(TEXT_SIZE_KEY));
  return Number.isFinite(saved) && saved > 0 ? clampSize(saved) : BR_FONT_SIZE.default;
}

export function saveTextSize(n: number): number {
  const size = clampSize(n);
  writePref(TEXT_SIZE_KEY, String(size));
  return size;
}
