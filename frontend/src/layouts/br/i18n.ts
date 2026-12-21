import i18n from '@/i18n';
import bn from '@/i18n/bn/br-shell.json';
import en from '@/i18n/en/br-shell.json';

export const BR_SHELL_NS = 'br-shell';

/** Registers the BR shell strings without editing core's i18n/index.ts. Safe to call more than once. */
export function registerBrShellStrings(): void {
  i18n.addResourceBundle('bn', BR_SHELL_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_SHELL_NS, en, true, false);
}
