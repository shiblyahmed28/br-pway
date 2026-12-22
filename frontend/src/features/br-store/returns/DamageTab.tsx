import { App as AntApp, Button, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useCancelDamage, useDamageList, useProposeDamage } from '@/api/brMove';
import { errorText } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';
import { ItemSelect } from './ItemSelect';

const POOLS = ['IMP', 'SAR', 'CON', 'PET', 'RLF'];
const GRADES = ['NEW', 'SH', 'US'];

/** Damage tab: report a quantity as damaged (it is blocked at once) and follow the reports. */
export function DamageTab({ office }: { office: string }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const list = useDamageList();
  const send = useProposeDamage();
  const cancel = useCancelDamage();
  const [item, setItem] = useState<string>();
  const [pool, setPool] = useState('IMP');
  const [grade, setGrade] = useState('NEW');
  const [qty, setQty] = useState('');
  const [reason, setReason] = useState('');
  const bn = i18n.language === 'bn';
  const submit = async () => {
    if (!item) return;
    try {
      await send.mutateAsync({ office, item, pool, grade, qty, reason });
      setQty('');
      setReason('');
      void message.success(t('ret.dmg.done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <div>
      <section className="br-out-card">
        <h2>{t('ret.dmg.title')}</h2>
        <p className="br-out-hint">{t('ret.dmg.hint')}</p>
        <div className="br-out-grid">
          <label className="br-out-field">
            <span>{t('ret.dmg.item')}</span>
            <ItemSelect office={office} label={t('ret.dmg.item')} value={item} onChange={setItem} />
          </label>
          <label className="br-out-field">
            <span>{t('ret.dmg.pool')}</span>
            <Select
              aria-label={t('ret.dmg.pool')}
              value={pool}
              onChange={setPool}
              options={POOLS.map((p) => ({ value: p, label: t(`pool.${p}`) }))}
            />
          </label>
          <label className="br-out-field">
            <span>{t('ret.dmg.grade')}</span>
            <Select
              aria-label={t('ret.dmg.grade')}
              value={grade}
              onChange={setGrade}
              options={GRADES.map((g) => ({ value: g, label: t(`out.grade.${g}`) }))}
            />
          </label>
          <label className="br-out-field">
            <span>{t('ret.dmg.qty')}</span>
            <Input
              aria-label={t('ret.dmg.qty')}
              value={qty}
              onChange={(e) => setQty(e.target.value)}
            />
          </label>
          <label className="br-out-field grow">
            <span>{t('ret.dmg.reason')}</span>
            <Input
              aria-label={t('ret.dmg.reason')}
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
            {t('ret.dmg.submit')}
          </Button>
        </div>
      </section>
      <section className="br-out-card">
        <h2>{t('ret.dmg.list')}</h2>
        <table className="br-out-table">
          <tbody>
            {list.data?.results.map((r) => (
              <tr key={r.id}>
                <td>{`${r.item_code} · ${bn ? r.item_name_bn : r.item_name_en}`}</td>
                <td className="num">{localizeDigits(Number(r.qty), i18n.language)}</td>
                <td>{t(`ret.dmg.stage.${r.stage}`)}</td>
                <td>
                  {r.stage === 'WAITING' && (
                    <Button size="small" onClick={() => void cancel.mutateAsync(r.id)}>
                      {t('ret.dmg.cancel')}
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
