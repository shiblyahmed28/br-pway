import { App as AntApp, Button, Input } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  useCancelReversal,
  useResendReversal,
  useReversals,
  type ReversalRow,
} from '@/api/brReversal';
import { errorText } from '@/api/errors';
import { ErrorState } from '@/components/states';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';

/** The reversals this store asked for: what waits, what was sent back for a better reason, what was done. */
export function ReversalTab({ office }: { office: string }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const list = useReversals(office);
  if (list.isError) return <ErrorState title={errorText(list.error)} />;
  return (
    <section className="br-out-card">
      <h2>{t('rev.list')}</h2>
      <p className="br-out-hint">{t('rev.listHint')}</p>
      {list.data?.results.length === 0 && <p>{t('rev.none')}</p>}
      <table className="br-out-table">
        <tbody>
          {list.data?.results.map((r) => (
            <tr key={r.id}>
              <td>{t(`rev.kind.${r.kind}`)}</td>
              <td>{localizeDigits(r.number, i18n.language)}</td>
              <td>
                {r.reason}
                {r.note && <div className="br-out-hint">{t('ret.note', { note: r.note })}</div>}
              </td>
              <td>
                {t(`rev.stage.${r.stage}`)}
                {r.reversal_number && (
                  <div className="br-out-hint">
                    {t('rev.by', { no: localizeDigits(r.reversal_number, i18n.language) })}
                  </div>
                )}
              </td>
              <td>{r.is_writer && <OwnRequest key={r.stage} row={r} />}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** What the writer may still do: give a better reason when it came back, or take the request back. */
function OwnRequest({ row }: { row: ReversalRow }) {
  const { t } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const resend = useResendReversal();
  const cancel = useCancelReversal();
  const [reason, setReason] = useState(row.reason);
  const run = async (work: Promise<unknown>, done: string) => {
    try {
      await work;
      void message.success(done);
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  if (row.stage !== 'WAITING' && row.stage !== 'SENT_BACK') return null;
  return (
    <div className="br-out-actions">
      {row.stage === 'SENT_BACK' && (
        <>
          <Input
            aria-label={`${t('rev.reason')} ${row.number}`}
            value={reason}
            maxLength={300}
            onChange={(e) => setReason(e.target.value)}
          />
          <Button
            type="primary"
            size="small"
            disabled={!reason.trim()}
            loading={resend.isPending}
            onClick={() => void run(resend.mutateAsync({ id: row.id, reason }), t('rev.sent'))}
          >
            {t('rev.again')}
          </Button>
        </>
      )}
      <Button
        size="small"
        loading={cancel.isPending}
        onClick={() => void run(cancel.mutateAsync(row.id), t('rev.cancelled'))}
      >
        {t('rev.cancel')}
      </Button>
    </div>
  );
}
