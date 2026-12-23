import i18n from '@/i18n';
import bn from '@/i18n/bn/br-map.json';
import en from '@/i18n/en/br-map.json';

export const BR_MAP_NS = 'br-map';

/** Registers the map strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrMapStrings(): void {
  i18n.addResourceBundle('bn', BR_MAP_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_MAP_NS, en, true, false);
}
