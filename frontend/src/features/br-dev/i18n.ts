import i18n from '@/i18n';
import bn from '@/i18n/bn/br-dev.json';
import en from '@/i18n/en/br-dev.json';

export const BR_DEV_NS = 'br-dev';

/** Registers the e-mail/SMS strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrDevStrings(): void {
  i18n.addResourceBundle('bn', BR_DEV_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_DEV_NS, en, true, false);
}
