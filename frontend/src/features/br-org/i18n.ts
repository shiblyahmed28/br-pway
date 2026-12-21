import i18n from '@/i18n';
import bn from '@/i18n/bn/br-org.json';
import en from '@/i18n/en/br-org.json';

export const BR_ORG_NS = 'br-org';

/** Registers the organogram strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrOrgStrings(): void {
  i18n.addResourceBundle('bn', BR_ORG_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_ORG_NS, en, true, false);
}
