import i18n from '@/i18n';
import bn from '@/i18n/bn/br-help.json';
import en from '@/i18n/en/br-help.json';

export const BR_HELP_NS = 'br-help';

/** Registers the BR help strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrHelpStrings(): void {
  i18n.addResourceBundle('bn', BR_HELP_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_HELP_NS, en, true, false);
}
