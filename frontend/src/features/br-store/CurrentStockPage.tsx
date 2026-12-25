import { Button, Checkbox, Input, Select, Tag } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { useStores } from '@/api/brDirectOut';
import { exportStock, useStock, type StockQuery, type StockRow } from '@/api/brStock';
import { useCan } from '@/auth/useCan';
import { formatNumber } from '@/features/br-common/format';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import './br-store.css';

registerBrStoreStrings();

const GAUGES = ['MG', 'BG', 'DG'];
const ALL = '';

const moveOf = (r: StockRow) =>
  new URLSearchParams({
    tab: 'move',
    office: r.office,
    item: r.item,
    code: r.item_code,
    pool: r.pool,
    grade: r.grade,
  }).toString();

/** Current stock: six states by store, item, category and condition; the office picker lists the caller's reach. */
export default function CurrentStockPage() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const [filters, setFilters] = useState<StockQuery>({
    office: [],
    pool: ALL,
    grade: ALL,
    gauge: ALL,
    q: '',
    below_reorder: false,
    out_of_stock: false,
    page: 1,
  });
  const stock = useStock(filters);
  const canMove = useCan()('br.store.pool_move');
  const stores = useStores(canMove);
  const bn = i18n.language === 'bn';
  const set = (part: Partial<StockQuery>) => setFilters((f) => ({ ...f, ...part, page: 1 }));
  const num = (v: string | null) => (v === null ? '' : localizeDigits(Number(v), i18n.language));
  const options = (codes: string[], label: (c: string) => string) => [
    { value: ALL, label: t('stock.all') },
    ...codes.map((c) => ({ value: c, label: label(c) })),
  ];
  const cols: [string, (r: StockRow) => string][] = [
    ['free', (r) => num(r.unrestricted)],
    ['reserved', (r) => num(r.reserved)],
    ['quality', (r) => num(r.quality)],
    ['blocked', (r) => num(r.blocked)],
    ['returns', (r) => num(r.returns)],
    ['transfer', (r) => num(r.in_transfer)],
    ['total', (r) => num(r.on_hand)],
    ['scale', (r) => num(r.sanction_scale)],
    ['reorder', (r) => num(r.reorder_level)],
    ['value', (r) => (r.value === null ? '' : formatNumber(Number(r.value), i18n.language, 2))],
  ];
  return (
    <div className="br-page br-out">
      <h1>{t('stock.title')}</h1>
      <p>{t('stock.subtitle')}</p>
      <section className="br-out-card">
        <div className="br-out-grid">
          <label className="br-out-field">
            <span>{t('stock.office')}</span>
            <Select
              mode="multiple"
              aria-label={t('stock.office')}
              allowClear
              placeholder={t('stock.all')}
              value={filters.office}
              onChange={(office) => set({ office })}
              options={stock.data?.offices.map((o) => ({
                value: o.key,
                label: bn ? o.name_bn : o.name_en,
              }))}
            />
          </label>
          <label className="br-out-field">
            <span>{t('stock.pool')}</span>
            <Select
              aria-label={t('stock.pool')}
              value={filters.pool}
              onChange={(pool) => set({ pool })}
              options={[
                { value: ALL, label: t('stock.all') },
                ...(stock.data?.pools ?? []).map((p) => ({
                  value: p.code,
                  label: bn ? p.name_bn : p.name_en,
                })),
              ]}
            />
          </label>
          <label className="br-out-field">
            <span>{t('stock.grade')}</span>
            <Select
              aria-label={t('stock.grade')}
              value={filters.grade}
              onChange={(grade) => set({ grade })}
              options={[
                { value: ALL, label: t('stock.all') },
                ...(stock.data?.grades ?? []).map((g) => ({
                  value: g.code,
                  label: bn ? g.name_bn : g.name_en,
                })),
              ]}
            />
          </label>
          <label className="br-out-field">
            <span>{t('stock.gauge')}</span>
            <Select
              aria-label={t('stock.gauge')}
              value={filters.gauge}
              onChange={(gauge) => set({ gauge })}
              options={options(GAUGES, (c) => c)}
            />
          </label>
          <label className="br-out-field grow">
            <span>{t('stock.search')}</span>
            <Input
              aria-label={t('stock.search')}
              value={filters.q}
              onChange={(e) => set({ q: e.target.value })}
            />
          </label>
        </div>
        <div className="br-out-actions">
          <Checkbox
            checked={filters.below_reorder}
            onChange={(e) => set({ below_reorder: e.target.checked })}
          >
            {t('stock.belowReorder')}
          </Checkbox>
          <Checkbox
            checked={filters.out_of_stock}
            onChange={(e) => set({ out_of_stock: e.target.checked })}
          >
            {t('stock.outOfStock')}
          </Checkbox>
          <Button onClick={() => void exportStock(filters, 'xlsx')}>{t('stock.excel')}</Button>
          <Button onClick={() => void exportStock(filters, 'pdf')}>{t('stock.pdf')}</Button>
        </div>
      </section>
      <section className="br-out-card">
        <table className="br-out-table">
          <thead>
            <tr>
              <th>{t('stock.col.item')}</th>
              <th>{t('stock.col.office')}</th>
              <th>{t('stock.col.pool')}</th>
              <th>{t('stock.col.grade')}</th>
              {cols.map(([k]) => (
                <th key={k} className="num">
                  {t(`stock.col.${k}`)}
                </th>
              ))}
              {canMove && <th />}
            </tr>
          </thead>
          <tbody>
            {stock.data?.results.map((r) => (
              <tr key={`${r.office}-${r.item}-${r.pool}-${r.grade}`}>
                <td>
                  {`${r.item_code} · ${bn ? r.item_name_bn : r.item_name_en}`}
                  {r.below_reorder && ' ▼'}
                  {r.over_sanction && (
                    <Tag color="orange" title={t('stock.overSanction')}>
                      {t('stock.overSanctionShort')}
                    </Tag>
                  )}
                </td>
                <td>{bn ? r.office_name_bn : r.office_name_en}</td>
                <td>{t(`pool.${r.pool}`)}</td>
                <td>{t(`out.grade.${r.grade}`)}</td>
                {cols.map(([k, f]) => (
                  <td key={k} className="num">
                    {f(r)}
                  </td>
                ))}
                {canMove && (
                  <td>
                    {Number(r.unrestricted) > 0 && stores.data?.some((s) => s.key === r.office) && (
                      <Link to={`/br/returns?${moveOf(r)}`}>{t('stock.move')}</Link>
                    )}
                  </td>
                )}
              </tr>
            ))}
            {stock.data && stock.data.results.length === 0 && (
              <tr>
                <td colSpan={cols.length + (canMove ? 5 : 4)}>{t('stock.empty')}</td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
}
