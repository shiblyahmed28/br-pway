import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import { PREF, readPref, writePref } from '@/prefs/storage';
import bnAudit from './bn/audit.json';
import bnNotifications from './bn/notifications.json';
import bnSettings from './bn/settings.json';
import bnImports from './bn/imports.json';
import bnIdentification from './bn/identification.json';
import bnCommon from './bn/common.json';
import bnErrors from './bn/errors.json';
import enAudit from './en/audit.json';
import enNotifications from './en/notifications.json';
import enSettings from './en/settings.json';
import enImports from './en/imports.json';
import enIdentification from './en/identification.json';
import enCommon from './en/common.json';
import enErrors from './en/errors.json';

export const LANGUAGES = ['en', 'bn'] as const;
export type Language = (typeof LANGUAGES)[number];
export const NAMESPACES = [
  'common',
  'errors',
  'audit',
  'settings',
  'notifications',
  'imports',
  'identification',
] as const;

function initialLanguage(): Language {
  const saved = readPref(PREF.language);
  return (
    LANGUAGES.find((l) => l === saved) ??
    LANGUAGES.find((l) => l === import.meta.env.VITE_DEFAULT_LANG) ??
    'en'
  );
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
      errors: enErrors,
      audit: enAudit,
      settings: enSettings,
      notifications: enNotifications,
      identification: enIdentification,
      imports: enImports,
    },
    bn: {
      common: bnCommon,
      errors: bnErrors,
      audit: bnAudit,
      settings: bnSettings,
      notifications: bnNotifications,
      identification: bnIdentification,
      imports: bnImports,
    },
  },
  interpolation: { escapeValue: false },
  react: { bindI18nStore: 'added' }, // re-render when the organization's terminology is merged in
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
