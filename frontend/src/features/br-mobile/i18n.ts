import i18n from '@/i18n';
import bn from '@/i18n/bn/br-mobile.json';
import en from '@/i18n/en/br-mobile.json';

export const BR_MOBILE_NS = 'br-mobile';

/** Registers the phone app strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrMobileStrings(): void {
  i18n.addResourceBundle('bn', BR_MOBILE_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_MOBILE_NS, en, true, false);
}
