import i18n from '@/i18n';
import bn from '@/i18n/bn/br-purchase.json';
import en from '@/i18n/en/br-purchase.json';

export const BR_PURCHASE_NS = 'br-purchase';

/** Registers the purchase strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrPurchaseStrings(): void {
  i18n.addResourceBundle('bn', BR_PURCHASE_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_PURCHASE_NS, en, true, false);
}
