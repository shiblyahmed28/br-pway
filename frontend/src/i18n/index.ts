import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import { PREF, readPref, writePref } from '@/prefs/storage';
import bnOrganizations from './bn/organizations.json';
import bnAccounts from './bn/accounts.json';
import bnRbac from './bn/rbac.json';
import bnCommon from './bn/common.json';
import bnErrors from './bn/errors.json';
import bnMenu from './bn/menu.json';
import enOrganizations from './en/organizations.json';
import enAccounts from './en/accounts.json';
import enRbac from './en/rbac.json';
import enCommon from './en/common.json';
import enErrors from './en/errors.json';
import enMenu from './en/menu.json';

export const LANGUAGES = ['en', 'bn'] as const;
export type Language = (typeof LANGUAGES)[number];
export const NAMESPACES = [
  'common',
  'menu',
  'errors',
  'organizations',
  'accounts',
  'rbac',
] as const;

function initialLanguage(): Language {
  const saved = readPref(PREF.language);
  return LANGUAGES.find((l) => l === saved) ?? 'en';
}

function syncDocument(language: string): void {
  document.documentElement.lang = language;
}

void i18n.use(initReactI18next).init({
  lng: initialLanguage(),
  fallbackLng: 'en',
  supportedLngs: [...LANGUAGES],
  ns: [...NAMESPACES],
  defaultNS: 'common',
  resources: {
    en: {
      common: enCommon,
      menu: enMenu,
      errors: enErrors,
      organizations: enOrganizations,
      accounts: enAccounts,
      rbac: enRbac,
    },
    bn: {
      common: bnCommon,
      menu: bnMenu,
      errors: bnErrors,
      organizations: bnOrganizations,
      accounts: bnAccounts,
      rbac: bnRbac,
    },
  },
  interpolation: { escapeValue: false },
  returnNull: false,
});

syncDocument(i18n.language);
i18n.on('languageChanged', syncDocument);

export function setLanguage(language: Language): void {
  writePref(PREF.language, language);
  void i18n.changeLanguage(language);
}

export function currentLanguage(): Language {
  return i18n.language === 'bn' ? 'bn' : 'en';
}

export default i18n;
