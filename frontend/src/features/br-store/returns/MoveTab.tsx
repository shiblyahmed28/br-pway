import { App as AntApp, Button, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import {
  useCancelMove,
  useCorrectMove,
  useMoveList,
  usePoolMove,
  type MoveRow,
} from '@/api/brMove';
import { errorText } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';
import { ItemSelect } from './ItemSelect';
import { ReversalButton } from './ReversalButton';

const POOLS = ['IMP', 'SAR', 'CON', 'PET', 'RLF'];
const GRADES = ['NEW', 'SH', 'US'];

/** Pool move: stock of this store from one category to another, with a challan number. */
export function MoveTab({ office }: { office: string }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const [params] = useSearchParams(); // filled in from a row of current stock
  const list = useMoveList();
  const send = usePoolMove();
  const resend = useCorrectMove();
  const cancel = useCancelMove();
  const [fixing, setFixing] = useState<string>(); // the move that was sent back and is in the form now
  const [code, setCode] = useState(params.get('code') ?? '');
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
      const body = {
        office,
        item,
        grade,
        from_pool: from,
        to_pool: to,
        to_grade: toGrade || undefined,
        qty,
        reason,
      };
      if (fixing) await resend.mutateAsync({ id: fixing, body });
      else await send.mutateAsync(body);
      setFixing(undefined);
      setQty('');
      setReason('');
      void message.success(t('ret.mv.waiting'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const correct = (r: MoveRow) => {
    setFixing(r.id);
    setItem(r.item ?? undefined);
    setCode(r.item_code);
    setFrom(r.pool);
    setGrade(r.grade);
    setTo(r.to_pool || r.pool);
    setToGrade(r.to_grade && r.to_grade !== r.grade ? r.to_grade : '');
    setQty(String(Number(r.qty)));
    setReason(r.reason);
  };
  const drop = async (id: string) => {
    try {
      await cancel.mutateAsync(id);
      if (fixing === id) setFixing(undefined);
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
              key={code}
              office={office}
              label={t('ret.mv.item')}
              value={item}
              onChange={setItem}
              code={code}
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
            loading={send.isPending || resend.isPending}
            onClick={() => void submit()}
          >
            {t(fixing ? 'ret.again' : 'ret.mv.submit')}
          </Button>
          {fixing && <Button onClick={() => setFixing(undefined)}>{t('ret.notNow')}</Button>}
        </div>
      </section>
      <section className="br-out-card">
        <h2>{t('ret.mv.list')}</h2>
        <table className="br-out-table">
          <tbody>
            {list.data?.results.map((r) => (
              <tr key={r.id}>
                <td>
                  {`${r.item_code} · ${bn ? r.item_name_bn : r.item_name_en}`}
                  <div className="br-out-hint">{r.reason}</div>
                </td>
                <td>{`${r.pool} → ${r.to_pool ?? ''}`}</td>
                <td className="num">{localizeDigits(Number(r.qty), i18n.language)}</td>
                <td>{r.challan_no ? localizeDigits(r.challan_no, i18n.language) : ''}</td>
                <td>
                  {t(`ret.mv.stage.${r.stage}`)}
                  {r.note && <div className="br-out-hint">{t('ret.note', { note: r.note })}</div>}
                </td>
                <td>
                  {r.stage === 'SENT_BACK' && r.mine && (
                    <Button size="small" onClick={() => correct(r)}>
                      {t('ret.correct')}
                    </Button>
                  )}
                  {['WAITING_INCHARGE', 'SENT_BACK'].includes(r.stage) && r.mine && (
                    <Button size="small" onClick={() => void drop(r.id)}>
                      {t('ret.mv.cancel')}
                    </Button>
                  )}
                  {['POSTED', 'REVERSED'].includes(r.stage) && (
                    <ReversalButton
                      kind="category_move"
                      paper={r.id}
                      number={r.challan_no ?? ''}
                      reversal={r.reversal}
                    />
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
