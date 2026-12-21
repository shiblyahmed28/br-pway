import { useTranslation } from 'react-i18next';
import { BR_ITEMS_NS, registerBrItemsStrings } from './i18n';
import { POOL_COLOR } from './poolColors';

registerBrItemsStrings();

/** A stock category chip in its pool colour (a tint of the colour behind, the colour as text), as in the mockup. */
export function PoolChip({ code }: { code: string }) {
  const { t } = useTranslation(BR_ITEMS_NS);
  const color = POOL_COLOR[code] ?? 'var(--muted)';
  return (
    <span
      className="br-pool-chip"
      style={{ color, background: `color-mix(in srgb, ${color} 10%, var(--card))` }}
    >
      {t(`cleanup.pool.${code}`, { defaultValue: code })}
    </span>
  );
}
