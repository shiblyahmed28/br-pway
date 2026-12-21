import i18n from '@/i18n';
import bn from '@/i18n/bn/br-comms.json';
import en from '@/i18n/en/br-comms.json';

export const BR_COMMS_NS = 'br-comms';

/** Registers the e-mail/SMS strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrCommsStrings(): void {
  i18n.addResourceBundle('bn', BR_COMMS_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_COMMS_NS, en, true, false);
}
