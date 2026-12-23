import i18n from '@/i18n';
import bn from '@/i18n/bn/br-dash.json';
import en from '@/i18n/en/br-dash.json';

export const BR_DASH_NS = 'br-dash';

/** Registers the dashboard strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrDashStrings(): void {
  i18n.addResourceBundle('bn', BR_DASH_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_DASH_NS, en, true, false);
}
