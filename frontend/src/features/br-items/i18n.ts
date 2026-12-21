import i18n from '@/i18n';
import bn from '@/i18n/bn/br-items.json';
import en from '@/i18n/en/br-items.json';

export const BR_ITEMS_NS = 'br-items';

/** Registers the item strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrItemsStrings(): void {
  i18n.addResourceBundle('bn', BR_ITEMS_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_ITEMS_NS, en, true, false);
}
