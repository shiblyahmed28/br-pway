import { App as AntApp, Button, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import { useMoveList, usePoolMove } from '@/api/brMove';
import { errorText } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';
import { ItemSelect } from './ItemSelect';

const POOLS = ['IMP', 'SAR', 'CON', 'PET', 'RLF'];
const GRADES = ['NEW', 'SH', 'US'];

/** Pool move: stock of this store from one category to another, with a challan number. */
export function MoveTab({ office }: { office: string }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const [params] = useSearchParams(); // filled in from a row of current stock
  const list = useMoveList();
  const send = usePoolMove();
  const [item, setItem] = useState<string | undefined>(params.get('item') ?? undefined);
  const [grade, setGrade] = useState(params.get('grade') ?? 'NEW');
  const [toGrade, setToGrade] = useState('');
  const [from, setFrom] = useState(params.get('pool') ?? 'IMP');
  const [to, setTo] = useState(params.get('pool') === 'SAR' ? 'IMP' : 'SAR');
  const [qty, setQty] = useState('');
  const [reason, setReason] = useState('');
  const bn = i18n.language === 'bn';
  const submit = async () => {
    if (!item) return;
    try {
      const made = await send.mutateAsync({
        office,
        item,
        grade,
        from_pool: from,
        to_pool: to,
        to_grade: toGrade || undefined,
        qty,
        reason,
      });
      setQty('');
      setReason('');
      void message.success(made.stage === 'POSTED' ? t('ret.mv.done') : t('ret.mv.waiting'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const pools = POOLS.map((p) => ({ value: p, label: t(`pool.${p}`) }));
  return (
    <div>
      <section className="br-out-card">
        <h2>{t('ret.mv.title')}</h2>
        <p className="br-out-hint">{t('ret.mv.hint')}</p>
        <div className="br-out-grid">
          <label className="br-out-field">
            <span>{t('ret.mv.item')}</span>
            <ItemSelect
              office={office}
              label={t('ret.mv.item')}
              value={item}
              onChange={setItem}
              code={params.get('code') ?? ''}
            />
          </label>
          <label className="br-out-field">
            <span>{t('ret.mv.grade')}</span>
            <Select
              aria-label={t('ret.mv.grade')}
              value={grade}
              onChange={setGrade}
              options={GRADES.map((g) => ({ value: g, label: t(`out.grade.${g}`) }))}
            />
          </label>
          <label className="br-out-field">
            <span>{t('ret.mv.from')}</span>
            <Select aria-label={t('ret.mv.from')} value={from} onChange={setFrom} options={pools} />
          </label>
          <label className="br-out-field">
            <span>{t('ret.mv.to')}</span>
            <Select aria-label={t('ret.mv.to')} value={to} onChange={setTo} options={pools} />
          </label>
          <label className="br-out-field">
            <span>{t('ret.mv.toGrade')}</span>
            <Select
              allowClear
              aria-label={t('ret.mv.toGrade')}
              value={toGrade || undefined}
              placeholder={t('ret.mv.sameGrade')}
              onChange={(v) => setToGrade(v ?? '')}
              options={GRADES.map((g) => ({ value: g, label: t(`out.grade.${g}`) }))}
            />
          </label>
          <label className="br-out-field">
            <span>{t('ret.mv.qty')}</span>
            <Input
              aria-label={t('ret.mv.qty')}
              value={qty}
              onChange={(e) => setQty(e.target.value)}
            />
          </label>
          <label className="br-out-field grow">
            <span>{t('ret.mv.reason')}</span>
            <Input
              aria-label={t('ret.mv.reason')}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
        </div>
        <div className="br-out-actions">
          <Button
            type="primary"
            disabled={!item || !qty || !reason}
            loading={send.isPending}
            onClick={() => void submit()}
          >
            {t('ret.mv.submit')}
          </Button>
        </div>
      </section>
      <section className="br-out-card">
        <h2>{t('ret.mv.list')}</h2>
        <table className="br-out-table">
          <tbody>
            {list.data?.results.map((r) => (
              <tr key={r.id}>
                <td>{`${r.item_code} · ${bn ? r.item_name_bn : r.item_name_en}`}</td>
                <td>{`${r.pool} → ${r.to_pool ?? ''}`}</td>
                <td className="num">{localizeDigits(Number(r.qty), i18n.language)}</td>
                <td>{r.challan_no ? localizeDigits(r.challan_no, i18n.language) : ''}</td>
                <td>{t(`ret.mv.stage.${r.stage}`)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
