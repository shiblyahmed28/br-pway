import type { TFunction } from 'i18next';
import i18n from '@/i18n';
import { auditWords } from './cards';
import { BR_DASH_NS, registerBrDashStrings } from './i18n';

registerBrDashStrings();
const words = (action: string, lang: string) =>
  auditWords(action, i18n.getFixedT(lang, BR_DASH_NS) as unknown as TFunction);

// Every action the settings write to the audit log (BUG-211: a removed store value was shown in English).
describe('auditWords', () => {
  it.each(['settings.value.changed', 'settings.value.cleared'])('has Bangla words for %s', (a) => {
    expect(words(a, 'bn')).not.toMatch(/[A-Za-z]/);
    expect(words(a, 'en')).toContain(': ');
  });
});
