import { useTranslation } from 'react-i18next';
import i18n from '@/i18n';
import { formatQty } from '@/i18n/decimal';
import { isFtIn } from '@/i18n/lengths';

/** The name of a unit in the language of the screen: টি, সেট; NOS, SET. A unit without a name here shows its code. */
export const unitName = (code: string | null | undefined, language: string): string =>
  code ? i18n.t(`common:unit.${code}`, { lng: language, defaultValue: code }) : '';

/** A quantity with its unit, in the language of the screen: ২৫টি, ৩ সেট, ৭১২'-৬"; 25 NOS (CO-256). */
export function qtyText(
  value: string | number | null | undefined,
  unit: string | null | undefined,
  language: string,
): string {
  const number = formatQty(String(value ?? 0), language, unit ?? undefined);
  if (isFtIn(unit ?? undefined)) return number; // feet and inches name themselves
  const name = unitName(unit, language);
  return name === 'টি' ? `${number}${name}` : `${number} ${name}`.trim();
}

/** The one place a screen writes a quantity with its unit. */
export function Qty({
  value,
  unit,
}: {
  value: string | number | null | undefined;
  unit: string | null | undefined;
}) {
  const { i18n: at } = useTranslation();
  return <>{qtyText(value, unit, at.language)}</>;
}
export function Unit({ code }: { code: string | null | undefined }) {
  const { i18n: at } = useTranslation();
  return <>{unitName(code, at.language)}</>;
}
