import { Button, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useFinder, type FinderQuery, type Source } from '@/api/brTransfer';
import { PoolChip } from '@/features/br-items/PoolChip';
import { localizeDigits } from '@/i18n/digits';
import { BR_TRANSFER_NS } from './i18n';
import { GRADES, ItemSelect } from './ItemSelect';

export interface Search {
  item: string;
  grade: string;
  qty: string;
  pool: string;
  office: string;
}

interface Props {
  offices: { key: string; label: string }[];
  canOrder: boolean;
  initial?: Partial<Search>;
  onOrder: (source: Source, search: Search, template: string) => void;
}

/** "Where is it in stock?": the stores in the caller's reach with spare stock, most spare first, then nearest. */
export function FinderCard({ offices, canOrder, initial, onOrder }: Props) {
  const { t, i18n } = useTranslation(BR_TRANSFER_NS);
  const [typed, setForm] = useState<Omit<Search, 'office'> & { office?: string }>({
    item: initial?.item ?? '',
    grade: initial?.grade ?? 'NEW',
    qty: initial?.qty ?? '1',
    pool: initial?.pool ?? '',
    office: initial?.office,
  });
  // until somebody chooses, the store of the newest request: only then can the server say who orders
  const form: Search = { ...typed, office: typed.office ?? offices[0]?.key ?? '' };
  const query = (f: Search): FinderQuery => ({
    item: f.item,
    grade: f.grade,
    qty: f.qty,
    ...(f.pool ? { pool: f.pool } : {}),
    ...(f.office ? { for_office: f.office } : {}),
  });
  const [asked, setAsked] = useState<FinderQuery | null>(initial?.item ? query(form) : null);
  const found = useFinder(asked);
  const bn = i18n.language === 'bn';
  const num = (v: number) => localizeDigits(v, i18n.language);
  const search = () => setAsked(query(form));
  return (
    <section className="br-out-card">
      <h3>{t('finder.title')}</h3>
      <div className="br-out-grid">
        <label className="br-out-field">
          <span>{t('finder.item')}</span>
          <ItemSelect
            label={t('finder.item')}
            value={form.item || undefined}
            onChange={(item) => setForm({ ...form, item })}
          />
        </label>
        <label className="br-out-field">
          <span>{t('finder.grade')}</span>
          <Select
            aria-label={t('finder.grade')}
            value={form.grade}
            onChange={(grade) => setForm({ ...form, grade })}
            options={GRADES.map((g) => ({ value: g, label: t(`gradeName.${g}`) }))}
          />
        </label>
        <label className="br-out-field">
          <span>{t('finder.qty')}</span>
          <Input
            aria-label={t('finder.qty')}
            value={form.qty}
            onChange={(e) => setForm({ ...form, qty: e.target.value })}
          />
        </label>
        <label className="br-out-field">
          <span>{t('finder.forOffice')}</span>
          <Select
            aria-label={t('finder.forOffice')}
            allowClear
            value={form.office || undefined}
            onChange={(office) => setForm({ ...form, office: office ?? '' })}
            options={offices.map((o) => ({ value: o.key, label: o.label }))}
          />
        </label>
      </div>
      <Button type="primary" disabled={!form.item} onClick={search}>
        {t('finder.search')}
      </Button>
      {asked && found.data && found.data.results.length === 0 && (
        <p className="br-out-hint">{t('finder.none')}</p>
      )}
      {found.data && found.data.results.length > 0 && (
        <table className="br-table">
          <thead>
            <tr>
              <th>{t('requests.office')}</th>
              <th>{t('finder.pool')}</th>
              <th className="num">{t('finder.free')}</th>
              <th className="num">{t('finder.reorder')}</th>
              <th className="num">{t('finder.spare')}</th>
              <th>{t('finder.distance')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {found.data.results.map((r) => (
              <tr key={`${r.office}-${r.pool}`}>
                <td>{bn ? r.office_name_bn : r.office_name_en}</td>
                <td>
                  <PoolChip code={r.pool} />
                </td>
                <td className="num">{num(r.free)}</td>
                <td className="num">{num(r.reorder)}</td>
                <td className="num">{num(r.spare)}</td>
                <td>{r.distance_km === null ? '—' : t('finder.km', { n: num(r.distance_km) })}</td>
                <td>
                  {canOrder && r.spare > 0 && r.may_order ? (
                    <Button
                      size="small"
                      type="primary"
                      onClick={() => onOrder(r, form, found.data?.order_text_template ?? '')}
                    >
                      {r.covers ? t('finder.order') : t('finder.partial')}
                    </Button>
                  ) : r.orders ? (
                    <span className="br-out-hint">
                      {t('finder.orders', {
                        posts: r.orders.posts.join('/'),
                        office: bn ? r.orders.name_bn : r.orders.name_en,
                      })}
                    </span>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
