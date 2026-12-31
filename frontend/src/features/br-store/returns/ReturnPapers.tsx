import { App as AntApp, Button, Input } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  useCancelReturn,
  useCorrectReturn,
  useReturnPapers,
  type ReturnPaper,
} from '@/api/brUnused';
import { errorText } from '@/api/errors';
import { PoolChip } from '@/features/br-items/PoolChip';
import { formatQty } from '@/i18n/decimal';
import { latinDigits, localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';
import { ReversalButton } from './ReversalButton';

/** Every return of the own stores and how far it is. The writer corrects one that was sent back right here. */
export function ReturnPapers() {
  const { t } = useTranslation(BR_STORE_NS);
  const list = useReturnPapers();
  const rows = list.data?.results ?? [];
  return (
    <section className="br-out-card">
      <h2>{t('ret.list.title')}</h2>
      {list.data && rows.length === 0 && <p>{t('ret.list.none')}</p>}
      {rows.length > 0 && (
        <table className="br-out-table">
          <thead>
            <tr>
              <th>{t('ret.list.number')}</th>
              <th>{t('ret.line')}</th>
              <th>{t('ret.dmg.pool')}</th>
              <th className="num">{t('ret.qty')}</th>
              <th>{t('ret.list.stage')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <Row key={r.id} r={r} />
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

function Row({ r }: { r: ReturnPaper }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const correct = useCorrectReturn();
  const cancel = useCancelReturn();
  const lang = i18n.language;
  const [qty, setQty] = useState(localizeDigits(Number(r.qty), lang));
  const number = localizeDigits(r.number, lang);
  const run = async (work: Promise<unknown>) => {
    try {
      await work;
      void message.success(t('ret.saved'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <tr>
      <td>{number}</td>
      <td>
        {`${r.item_code} · ${lang === 'bn' ? r.item_name_bn : r.item_name_en || r.item_name_bn}`}
        {r.reason && <div className="br-out-hint">{r.reason}</div>}
      </td>
      <td>
        {r.pool && <PoolChip code={r.pool} />} {r.grade && t(`out.grade.${r.grade}`)}
      </td>
      <td className="num">
        {r.stage === 'SENT_BACK' && r.mine ? (
          <Input
            aria-label={`${t('ret.qty')} ${number}`}
            value={qty}
            onChange={(e) => setQty(e.target.value)}
          />
        ) : (
          `${formatQty(String(r.qty), lang, r.uom)} ${r.uom}`
        )}
      </td>
      <td>
        {t(`ret.stage.${r.stage}`)}
        {r.note && <div className="br-out-hint">{t('ret.note', { note: r.note })}</div>}
      </td>
      <td>
        {r.stage === 'SENT_BACK' && r.mine && (
          <Button
            size="small"
            type="primary"
            disabled={!qty.trim()}
            loading={correct.isPending}
            onClick={() => void run(correct.mutateAsync({ id: r.id, qty: latinDigits(qty) }))}
          >
            {t('ret.again')}
          </Button>
        )}
        {['WAITING', 'SENT_BACK'].includes(r.stage) && r.mine && (
          <Button
            size="small"
            loading={cancel.isPending}
            onClick={() => void run(cancel.mutateAsync({ id: r.id }))}
          >
            {t('ret.cancel')}
          </Button>
        )}
        {r.stage === 'POSTED' && (
          <ReversalButton kind="return" paper={r.id} number={r.item_code} reversal={r.reversal} />
        )}
      </td>
    </tr>
  );
}
