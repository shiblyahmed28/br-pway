import { App as AntApp, Button, Input } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import { useCancelMove, useMoveList, useSendMove, type MoveRow } from '@/api/brMove';
import { errorText } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';
import { PaperLines, isFilled, paperLine } from './PaperLines';
import { ReversalButton } from './ReversalButton';
import { RowLines } from './RowLines';

/** Category move: stock of this store from one category to another, one or more items under one number. */
export function MoveTab({ office }: { office: string }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const [params] = useSearchParams(); // filled in from a row of current stock
  const list = useMoveList();
  const send = useSendMove();
  const cancel = useCancelMove();
  const [fixing, setFixing] = useState<string>(); // the move that was sent back and is in the form now
  const [lines, setLines] = useState(() => [
    paperLine({
      item: params.get('item') ?? undefined,
      code: params.get('code') ?? '',
      pool: params.get('pool') ?? 'IMP',
      grade: params.get('grade') ?? 'NEW',
      to_pool: params.get('pool') === 'SAR' ? 'IMP' : 'SAR',
    }),
  ]);
  const [reason, setReason] = useState('');
  const reset = () => {
    setFixing(undefined);
    setLines([paperLine()]);
    setReason('');
  };
  const submit = async () => {
    const body = {
      office,
      lines: lines.map((l) => ({
        item: l.item ?? '',
        grade: l.grade,
        from_pool: l.pool,
        to_pool: l.to_pool,
        to_grade: l.to_grade || undefined,
        qty: l.qty,
      })),
      reason,
    };
    try {
      await send.mutateAsync({ id: fixing, body });
      reset();
      void message.success(t('ret.mv.waiting'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const correct = (r: MoveRow) => {
    setFixing(r.id);
    setLines(
      r.lines.map((l) =>
        paperLine({
          item: l.item,
          code: l.item_code,
          pool: l.pool,
          grade: l.grade,
          qty: String(Number(l.qty)),
          to_pool: l.to_pool || l.pool,
          to_grade: l.to_grade !== l.grade ? l.to_grade : '',
        }),
      ),
    );
    setReason(r.reason);
  };
  const drop = async (id: string) => {
    try {
      await cancel.mutateAsync(id);
      if (fixing === id) reset();
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <div>
      <section className="br-out-card">
        <h2>{t('ret.mv.title')}</h2>
        <p className="br-out-hint">{t('ret.mv.hint')}</p>
        <PaperLines office={office} lines={lines} onChange={setLines} moves />
        <div className="br-out-grid">
          <label className="br-out-field grow">
            <span>{t('ret.mv.reason')}</span>
            <Input
              aria-label={t('ret.mv.reason')}
              maxLength={300}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
        </div>
        <div className="br-out-actions">
          <Button
            type="primary"
            disabled={!lines.every(isFilled) || !reason.trim()}
            loading={send.isPending}
            onClick={() => void submit()}
          >
            {t(fixing ? 'ret.again' : 'ret.mv.submit')}
          </Button>
          {fixing && <Button onClick={reset}>{t('ret.notNow')}</Button>}
        </div>
      </section>
      <section className="br-out-card">
        <h2>{t('ret.mv.list')}</h2>
        <table className="br-out-table">
          <tbody>
            {list.data?.results.map((r) => (
              <tr key={r.id}>
                <td>
                  <RowLines lines={r.lines} />
                  <div className="br-out-hint">{r.reason}</div>
                </td>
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
