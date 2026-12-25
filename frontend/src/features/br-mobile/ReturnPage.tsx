import { App as AntApp } from 'antd';
import { useState } from 'react';
import { useAskReturn, useReturnable } from '@/api/brMobile';
import type { Returnable } from '@/api/brMobile';
import { errorText } from '@/api/errors';
import { MIcon } from './MIcon';
import { Head, ListState, Note, Pic, Stepper } from './parts';
import { useWords } from './words';

/** Unused items: the person says what comes back, the store takes it and books it. */
export default function ReturnPage() {
  const { t, pick, digits, qty } = useWords();
  const { message } = AntApp.useApp();
  const list = useReturnable();
  const ask = useAskReturn();
  const [open, setOpen] = useState<Returnable | null>(null);
  const [amount, setAmount] = useState('');
  const [reason, setReason] = useState('');
  const rows = list.data?.results ?? [];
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
              <Pic icon="ret" tone="teal" />
              <div className="grow">
                <b>{pick(r.item_name_bn, r.item_name_en)}</b>
                <small>
                  {digits(r.number)} · {t('return.left', { n: qty(r.can_return), uom: r.uom })}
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
      </div>
    </>
  );
}
