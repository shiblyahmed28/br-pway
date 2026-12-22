import i18n from '@/i18n';
import bn from '@/i18n/bn/br-reports.json';
import en from '@/i18n/en/br-reports.json';

export const BR_REPORTS_NS = 'br-reports';

/** Registers the report strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrReportsStrings(): void {
  i18n.addResourceBundle('bn', BR_REPORTS_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_REPORTS_NS, en, true, false);
}
