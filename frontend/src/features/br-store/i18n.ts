import i18n from '@/i18n';
import bn from '@/i18n/bn/br-store.json';
import en from '@/i18n/en/br-store.json';

export const BR_STORE_NS = 'br-store';

/** Registers the store strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrStoreStrings(): void {
  i18n.addResourceBundle('bn', BR_STORE_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_STORE_NS, en, true, false);
}
