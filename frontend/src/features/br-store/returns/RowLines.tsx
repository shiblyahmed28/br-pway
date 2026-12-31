import { useTranslation } from 'react-i18next';
import type { MoveRowLine } from '@/api/brMove';
import { formatQty } from '@/i18n/decimal';
import { PoolChip } from '@/features/br-items/PoolChip';
import { BR_STORE_NS } from '../i18n';

/** The items of one paper in a list: name, quantity, and where it lies or goes. */
export function RowLines({ lines }: { lines: MoveRowLine[] }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const bn = i18n.language === 'bn';
  return (
    <>
      {lines.map((l, i) => (
        <div key={i}>
          {`${l.item_code} · ${bn ? l.item_name_bn : l.item_name_en || l.item_name_bn}, `}
          <b>{`${formatQty(String(l.qty), i18n.language, l.uom)} ${l.uom}`}</b>{' '}
          <PoolChip code={l.pool} /> {t(`out.grade.${l.grade}`)}
          {l.to_pool && (
            <>
              {' → '}
              <PoolChip code={l.to_pool} /> {t(`out.grade.${l.to_grade}`)}
            </>
          )}
        </div>
      ))}
    </>
  );
}
