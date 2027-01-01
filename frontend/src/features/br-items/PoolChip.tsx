import { useTranslation } from 'react-i18next';
import { BR_ITEMS_NS, registerBrItemsStrings } from './i18n';
import { POOL_COLOR } from './poolColors';

registerBrItemsStrings();

/** A stock category: a mark in its colour and the name in ink, because not every colour can be read as text. */
export function PoolChip({ code }: { code: string }) {
  const { t } = useTranslation(BR_ITEMS_NS);
  const color = POOL_COLOR[code] ?? 'var(--mut)';
  return (
    <span className="br-pool-chip">
      <i style={{ background: color }} aria-hidden="true" />
      {t(`cleanup.pool.${code}`, { defaultValue: code })}
    </span>
  );
}
