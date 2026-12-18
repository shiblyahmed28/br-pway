import { Button } from 'antd';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import { PageHead } from '@/components/PageHead';
import { WarehousePicker } from '@/components/WarehousePicker';
import { StockNav } from './common';
import { DateFilter, TypeFilter } from './filters';
import { MovementList } from './MovementTable';

const KEYS = ['warehouse', 'txn_type', 'date_from', 'date_to', 'item', 'lot', 'unit'] as const;
type Key = (typeof KEYS)[number];

/** The ledger viewer. The filters live in the address, so a lot or unit page can link straight to its movements. */
export default function LedgerPage() {
  const { t } = useTranslation('inventory');
  const [search, setSearch] = useSearchParams();
  const params = Object.fromEntries(KEYS.map((k) => [k, search.get(k) ?? undefined]));
  const set = (key: Key, value: string | undefined) =>
    setSearch(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (value) next.set(key, value);
        else next.delete(key);
        return next;
      },
      { replace: true },
    );
  return (
    <>
      <PageHead title={t('ledger.title')} note={t('ledger.note')} />
      <StockNav />
      <div className="card">
        <div className="filter-bar" role="search">
          <div className="filter-wide">
            <WarehousePicker
              value={params.warehouse}
              onChange={(v: string | null) => set('warehouse', v ?? undefined)}
              activeOnly={false}
            />
          </div>
          <TypeFilter value={params.txn_type} onChange={(v) => set('txn_type', v)} />
          <DateFilter
            label={t('ledger.from')}
            value={params.date_from}
            onChange={(v) => set('date_from', v)}
          />
          <DateFilter
            label={t('ledger.to')}
            value={params.date_to}
            onChange={(v) => set('date_to', v)}
          />
          <Button onClick={() => setSearch({}, { replace: true })}>
            {t('table.resetFilters', { ns: 'common' })}
          </Button>
        </div>
        <MovementList params={params} />
      </div>
    </>
  );
}
export { LedgerPage as Component };
