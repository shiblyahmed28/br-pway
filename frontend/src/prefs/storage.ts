// Preferences (theme, language, brand colour) live in localStorage until server sync arrives.
// FUTURE(1.5): sync with /me/preferences/. Storage can be blocked or full, so every access is guarded.
export function readPref(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function writePref(key: string, value: string | null): void {
  try {
    if (value === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, value);
  } catch {
    /* blocked or full: the preference simply is not remembered */
  }
}

export const PREF = { theme: 'si-theme', language: 'si-lang', brand: 'si-brand' } as const;
