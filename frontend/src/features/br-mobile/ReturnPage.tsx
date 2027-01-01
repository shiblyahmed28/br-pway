import { App as AntApp } from 'antd';
import { useState } from 'react';
import { useAskReturn, useReturnable } from '@/api/brMobile';
import { useCancelReturn, useCorrectReturn, type ReturnPaper } from '@/api/brUnused';
import type { Returnable } from '@/api/brMobile';
import { errorText } from '@/api/errors';
import { latinDigits } from '@/i18n/digits';
import { MIcon } from './MIcon';
import { Head, ListState, Note, Pic, Stepper } from './parts';
import { useWords } from './words';

/** Unused items: the person says what comes back; the In-Charge of the store answers, then it is stock again. */
export default function ReturnPage() {
  const { t, pick, digits, qtyUnit } = useWords();
  const { message } = AntApp.useApp();
  const list = useReturnable();
  const ask = useAskReturn();
  const [open, setOpen] = useState<Returnable | null>(null);
  const [amount, setAmount] = useState('');
  const [reason, setReason] = useState('');
  const rows = list.data?.results ?? [];
  const asked = list.data?.asked ?? [];
  const same = (r: Returnable) => open?.requisition === r.requisition && open.line_no === r.line_no;
  const submit = async () => {
    if (!open) return;
    try {
      await ask.mutateAsync({
        requisition: open.requisition,
        line_no: open.line_no,
        qty: amount,
        reason,
      });
      setOpen(null);
      void message.success(t('return.sent'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <>
      <Head title={t('tile.return')} sub={t('tile.returnSub')} back="/m" />
      <div className="br-m-body">
        <Note>{t('return.how')}</Note>
        <ListState query={list} empty={rows.length === 0} text={t('return.none')} />
        <ul className="br-m-list">
          {rows.map((r) => (
            <li key={`${r.requisition}-${r.line_no}`} className="br-m-item wrap">
              <Pic icon="ret" tone="blue" />
              <div className="grow">
                <b>{pick(r.item_name_bn, r.item_name_en)}</b>
                <small>
                  {digits(r.number)} · {t('return.left', { n: qtyUnit(r.can_return, r.uom) })}
                </small>
              </div>
              {!same(r) && (
                <button
                  type="button"
                  className="br-m-btn out small"
                  aria-label={t('return.openItem', { what: pick(r.item_name_bn, r.item_name_en) })}
                  onClick={() => {
                    setOpen(r);
                    setAmount(r.ft_in ? '' : '1');
                    setReason('');
                  }}
                >
                  {t('return.open')}
                </button>
              )}
              {same(r) && (
                <div className="br-m-inline">
                  <Stepper
                    label={t('return.qty')}
                    value={amount}
                    max={Number(r.can_return)}
                    typed={r.ft_in}
                    onChange={setAmount}
                  />
                  <input
                    className="br-m-field"
                    aria-label={t('return.reason')}
                    placeholder={t('return.reason')}
                    maxLength={300}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                  />
                  <button
                    type="button"
                    className="br-m-btn"
                    disabled={ask.isPending || amount.trim() === '' || amount === '0'}
                    onClick={() => void submit()}
                  >
                    <MIcon name="send" size={18} /> {t('return.send')}
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
        {asked.length > 0 && <h2>{t('return.asked')}</h2>}
        <ul className="br-m-list">
          {asked.map((r) => (
            <Asked key={r.id} r={r} />
          ))}
        </ul>
      </div>
    </>
  );
}

/** One earlier request and its answer. Sent back, the quantity is corrected here. */
function Asked({ r }: { r: ReturnPaper }) {
  const { t, pick, digits, qtyUnit } = useWords();
  const { message } = AntApp.useApp();
  const correct = useCorrectReturn();
  const cancel = useCancelReturn();
  const [amount, setAmount] = useState(digits(Number(r.qty)));
  const run = async (work: Promise<unknown>, said: string) => {
    try {
      await work;
      void message.success(said);
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const what = pick(r.item_name_bn, r.item_name_en);
  return (
    <li className="br-m-item wrap">
      <Pic icon="ret" tone="blue" />
      <div className="grow">
        <b>
          {what} · {qtyUnit(r.qty, r.uom)}
        </b>
        <small>
          {digits(r.number)} · {t(`returnState.${r.stage}`)}
          {r.note && ` — ${r.note}`}
        </small>
      </div>
      {r.stage === 'SENT_BACK' && (
        <div className="br-m-inline">
          <input
            className="br-m-field"
            aria-label={`${t('return.qty')} ${what}`}
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
          <button
            type="button"
            className="br-m-btn"
            disabled={correct.isPending || amount.trim() === ''}
            onClick={() =>
              void run(
                correct.mutateAsync({ id: r.id, qty: latinDigits(amount) }),
                t('return.sent'),
              )
            }
          >
            {t('return.again')}
          </button>
        </div>
      )}
      {['WAITING', 'SENT_BACK'].includes(r.stage) && (
        <button
          type="button"
          className="br-m-btn out small"
          disabled={cancel.isPending}
          onClick={() => void run(cancel.mutateAsync({ id: r.id }), t('return.cancelled'))}
        >
          {t('return.cancel')}
        </button>
      )}
    </li>
  );
}
