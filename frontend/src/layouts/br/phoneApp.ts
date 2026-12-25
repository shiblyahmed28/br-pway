import { useEffect } from 'react';
import { BR_TOKENS } from '@/theme/br/tokens';

/** While a phone page is open the browser sees BR's own manifest and bar colour, so "Install app" installs `/m`. */
export function usePhoneApp(): void {
  useEffect(() => {
    const undo = [
      swap('link[rel="manifest"]', 'href', '/br/manifest.webmanifest'),
      swap('link[rel="apple-touch-icon"]', 'href', '/br/icon-192.png'),
      swap('meta[name="theme-color"]', 'content', BR_TOKENS.g800),
    ];
    return () => undo.forEach((f) => f());
  }, []);
}

function swap(selector: string, name: string, value: string): () => void {
  const el = document.head.querySelector(selector);
  const before = el?.getAttribute(name);
  el?.setAttribute(name, value);
  return () => {
    if (el && before != null) el.setAttribute(name, before);
  };
}
