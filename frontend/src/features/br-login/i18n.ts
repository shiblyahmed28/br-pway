import i18n from '@/i18n';
import bn from '@/i18n/bn/br-login.json';
import en from '@/i18n/en/br-login.json';

export const BR_LOGIN_NS = 'br-login';

export function registerBrLoginStrings(): void {
  i18n.addResourceBundle('bn', BR_LOGIN_NS, bn, true, false);
  i18n.addResourceBundle('en', BR_LOGIN_NS, en, true, false);
}
