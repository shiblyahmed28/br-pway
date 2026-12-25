import { Button, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { CountInput } from '@/api/brAudit';
import { BR_STORE_NS } from './i18n';
import { ItemSelect } from './returns/ItemSelect';

const GRADES = ['NEW', 'SH', 'US'];

interface Props {
  office: string;
  /** The category of the count, or empty when it covers all of them. */
  pool: string;
  pools: string[];
  busy: boolean;
  onAdd: (line: CountInput) => Promise<boolean>;
}

/** Stock on the shelf that the sheet does not list: it becomes a line of the count. */
export function FoundStock({ office, pool, pools, busy, onAdd }: Props) {
  const { t } = useTranslation(BR_STORE_NS);
  const [item, setItem] = useState<string>();
  const [kind, setKind] = useState(pool || pools[0]);
  const [grade, setGrade] = useState('NEW');
  const [counted, setCounted] = useState('');
  const [reason, setReason] = useState('');
  const add = async () => {
    if (!(await onAdd({ item, pool: kind, grade, counted, reason }))) return;
    setItem(undefined);
    setCounted('');
    setReason('');
  };
  return (
    <div role="group" aria-label={t('audit.found.title')}>
      <h3>{t('audit.found.title')}</h3>
      <p className="br-out-hint">{t('audit.found.hint')}</p>
      <div className="br-out-grid">
        <label className="br-out-field">
          <span>{t('audit.col.item')}</span>
          <ItemSelect
            office={office}
            label={t('audit.found.item')}
            value={item}
            onChange={setItem}
          />
        </label>
        <label className="br-out-field">
          <span>{t('audit.start.pool')}</span>
          <Select
            aria-label={t('audit.found.pool')}
            disabled={Boolean(pool)}
            value={kind}
            onChange={setKind}
            options={pools.map((p) => ({ value: p, label: t(`pool.${p}`) }))}
          />
        </label>
        <label className="br-out-field">
          <span>{t('audit.col.grade')}</span>
          <Select
            aria-label={t('audit.found.grade')}
            value={grade}
            onChange={setGrade}
            options={GRADES.map((g) => ({ value: g, label: t(`out.grade.${g}`) }))}
          />
        </label>
        <label className="br-out-field">
          <span>{t('audit.col.counted')}</span>
          <Input
            aria-label={t('audit.found.counted')}
            value={counted}
            onChange={(e) => setCounted(e.target.value)}
          />
        </label>
        <label className="br-out-field grow">
          <span>{t('audit.col.reason')}</span>
          <Input
            aria-label={t('audit.found.reason')}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </label>
      </div>
      <div className="br-out-actions">
        <Button
          disabled={!item || !counted.trim() || !reason.trim()}
          loading={busy}
          onClick={() => void add()}
        >
          {t('audit.found.add')}
        </Button>
      </div>
    </div>
  );
}
