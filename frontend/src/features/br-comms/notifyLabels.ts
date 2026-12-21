import type { TFunction } from 'i18next';

/** "OFFICE_POST:SSAE" -> "SSAE of the office"; a plain kind has its own label. */
export function kindLabel(t: TFunction, kind: string): string {
  const [name, post] = kind.split(':');
  return post ? t(`notify.kind.${name}`, { post }) : t(`notify.kind.${name}`);
}

export function eventName(event: { name_bn: string; name_en: string }, language: string): string {
  return language === 'bn' ? event.name_bn : event.name_en;
}
