import { Button, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useStock } from '@/api/brDirectOut';
import type { StockItem } from '@/api/brDirectOut';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';
import { newLine } from './state';
import type { LineState } from './state';

const CLOSE = '\u2715';

interface Props {
  office: string;
  lines: LineState[];
  items: Record<string, StockItem>;
  onItems: (found: StockItem[]) => void;
  onChange: (lines: LineState[]) => void;
}

/** Step 2: items with live stock. The item box searches code and both names; the category and grade lists hold
 *  only what the store has; the quantity accepts feet-inches for rails. */
export function LineEditor({ office, lines, items, onItems, onChange }: Props) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const bn = i18n.language === 'bn';
  const [q, setQ] = useState('');
  const found = useStock(office, q);
  const options = found.data ?? [];
  const label = (i: StockItem) => `${i.code} · ${bn ? i.name_bn : i.name_en}`;
  const patch = (key: string, p: Partial<LineState>) =>
    onChange(lines.map((l) => (l.key === key ? { ...l, ...p } : l)));
  const pick = (key: string, id: string) => {
    const item = options.find((o) => o.id === id) ?? items[id];
    if (!item) return;
    onItems([item]);
    const first = item.stock[0];
    patch(key, { item: id, pool: first?.pool ?? '', grade: first?.grade ?? '', qty: '' });
  };
  return (
    <div>
      {lines.map((line, index) => {
        const item = items[line.item];
        const pools = [...new Set(item?.stock.map((s) => s.pool) ?? [])];
        const grades = item?.stock.filter((s) => s.pool === line.pool).map((s) => s.grade) ?? [];
        const place = item?.stock.find((s) => s.pool === line.pool && s.grade === line.grade);
        return (
          <div className="br-out-line" key={line.key} data-testid={`line-${index}`}>
            <label className="br-out-field grow">
              <span>{t('out.items.item')}</span>
              <Select
                aria-label={t('out.items.item')}
                showSearch
                filterOption={false}
                value={line.item || undefined}
                placeholder={t('out.items.search')}
                onSearch={setQ}
                onChange={(v) => pick(line.key, v)}
                options={[
                  // after the matches: Enter takes the first one, which must not be the old choice
                  ...options,
                  ...(item && !options.some((o) => o.id === item.id) ? [item] : []),
                ].map((i) => ({ value: i.id, label: label(i) }))}
              />
            </label>
            <label className="br-out-field">
              <span>{t('out.items.pool')}</span>
              <Select
                aria-label={t('out.items.pool')}
                value={line.pool || undefined}
                disabled={!item}
                onChange={(v) =>
                  patch(line.key, {
                    pool: v,
                    grade: item?.stock.find((s) => s.pool === v)?.grade ?? '',
                  })
                }
                options={pools.map((p) => ({
                  value: p,
                  label: t(`out.pool.${p}`, { defaultValue: p }),
                }))}
              />
            </label>
            <label className="br-out-field">
              <span>{t('out.items.grade')}</span>
              <Select
                aria-label={t('out.items.grade')}
                value={line.grade || undefined}
                disabled={!item}
                onChange={(v) => patch(line.key, { grade: v })}
                options={grades.map((g) => ({
                  value: g,
                  label: t(`out.grade.${g}`, { defaultValue: g }),
                }))}
              />
            </label>
            <div className="br-out-field">
              <span>{t('out.items.available')}</span>
              <div className="br-out-avail" data-testid={`avail-${index}`}>
                {place
                  ? `${localizeDigits(Number(place.available), i18n.language)} ${item?.uom ?? ''}`
                  : '—'}
              </div>
            </div>
            <label className="br-out-field">
              <span>
                {t('out.items.qty')} <b className="br-out-req">*</b>
              </span>
              <Input
                aria-label={t('out.items.qty')}
                inputMode={item?.ft_in ? 'text' : 'decimal'}
                placeholder={item?.ft_in ? t('out.items.ftIn') : ''}
                value={line.qty}
                onChange={(e) => patch(line.key, { qty: e.target.value })}
              />
            </label>
            <Button
              type="text"
              danger
              aria-label={t('out.items.remove')}
              disabled={lines.length === 1}
              onClick={() => onChange(lines.filter((l) => l.key !== line.key))}
            >
              {CLOSE}
            </Button>
          </div>
        );
      })}
      <Button onClick={() => onChange([...lines, newLine()])}>{t('out.items.add')}</Button>
      <p className="br-out-hint">{t('out.items.hint')}</p>
    </div>
  );
}
