import { App as AntApp, Button, Input, Tag } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useParams } from 'react-router';
import { PrForm } from './PurchaseRequisitionPage';
import {
  useApprovePr,
  useCancelPr,
  useClosePr,
  usePr,
  useRejectPr,
  useSendBackPr,
  useSubmitPr,
} from '@/api/brPurchase';
import { errorText } from '@/api/errors';
import { ErrorState, LoadingState } from '@/components/states';
import { useCan } from '@/auth/useCan';
import { formatDateTime } from '@/components/datetime';
import { formatQty } from '@/i18n/decimal';
import { localizeDigits } from '@/i18n/digits';
import { formatNumber } from '@/features/br-common/format';
import { BR_PURCHASE_NS, registerBrPurchaseStrings } from './i18n';
import '../br-store/br-store.css';

registerBrPurchaseStrings();

/** One purchase requisition: lines with asked, approved and received, the timeline, and the step for the caller. */
export default function PrDetailPage() {
  const { id } = useParams();
  const { t, i18n } = useTranslation(BR_PURCHASE_NS);
  const { message } = AntApp.useApp();
  const can = useCan();
  const pr = usePr(id);
  const submit = useSubmitPr();
  const cancel = useCancelPr();
  const approve = useApprovePr();
  const back = useSendBackPr();
  const reject = useRejectPr();
  const close = useClosePr();
  const [cut, setCut] = useState<Record<number, string>>({});
  const [comment, setComment] = useState('');
  const [reason, setReason] = useState('');
  const [editing, setEditing] = useState(false);
  const d = pr.data;
  if (pr.isError) return <ErrorState title={errorText(pr.error)} />;
  if (!d) return <LoadingState />;
  const bn = i18n.language === 'bn';
  const qtyOf = (v: number | null, uom: string) =>
    v === null ? '—' : `${formatQty(String(v), i18n.language, uom)} ${uom}`;
  const money = (v: number | null) =>
    v === null ? '—' : formatNumber(Number(v), i18n.language, 2);
  const run = async (work: Promise<unknown>) => {
    try {
      await work;
      void message.success(t('detail.done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const quantities = Object.fromEntries(
    Object.entries(cut)
      .filter(([, v]) => v !== '')
      .map(([k, v]) => [k, v]),
  );
  return (
    <div className="br-page br-out">
      <p>
        <Link to="/br/pr">{t('detail.back')}</Link>
      </p>
      <h1>
        {t('detail.title')} {d.no} <Tag>{t(`status.${d.status}`)}</Tag>
      </h1>
      <p>
        {d.justification} · {t('detail.total')}: {money(d.est_total)}
      </p>
      {d.missing_rates > 0 && (
        <p className="br-pr-norate">
          {t(['DRAFT', 'IN_APPROVAL'].includes(d.status) ? 'rate.toCe' : 'rate.missing', {
            n: localizeDigits(d.missing_rates, i18n.language),
          })}
        </p>
      )}
      {d.note && (
        <p className="br-out-hint">
          {t('detail.note')}: {d.note}
        </p>
      )}
      {d.closed_reason && (
        <p className="br-out-hint">
          {t('detail.closedReason')}: {d.closed_reason}
        </p>
      )}
      <table className="br-table">
        <thead>
          <tr>
            <th>{t('detail.item')}</th>
            <th className="num">{t('detail.asked')}</th>
            <th className="num">{t('detail.approved')}</th>
            <th className="num">{t('detail.received')}</th>
            <th className="num">{t('detail.rate')}</th>
            {d.can_approve && <th>{t('detail.approveQty')}</th>}
          </tr>
        </thead>
        <tbody>
          {d.lines.map((l) => (
            <tr key={l.line_no}>
              <td>
                {l.item_code} · {bn ? l.item_name_bn : l.item_name_en} (
                {t(`pool.${l.pool}`, l.pool)})
              </td>
              <td className="num">{qtyOf(l.qty, l.uom)}</td>
              <td className="num">{qtyOf(l.approved_qty, l.uom)}</td>
              <td className="num">{qtyOf(l.qty_received, l.uom)}</td>
              <td className="num">
                {l.est_rate === null ? (
                  <span className="br-pr-norate">{t('rate.none')}</span>
                ) : (
                  money(l.est_rate)
                )}
              </td>
              {d.can_approve && (
                <td>
                  <Input
                    size="small"
                    aria-label={`${t('detail.approveQty')} ${l.item_code}`}
                    placeholder={localizeDigits(l.approved_qty ?? l.qty, i18n.language)}
                    value={cut[l.line_no] ?? ''}
                    onChange={(e) => setCut({ ...cut, [l.line_no]: e.target.value })}
                  />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {editing && <PrForm edit={d} onClose={() => setEditing(false)} />}
      {d.steps.length > 0 && (
        <section className="br-out-card">
          <h2>{t('detail.timeline')}</h2>
          <ol className="br-req-line" aria-label={t('detail.timeline')}>
            {d.steps.map((x) => (
              <li key={x.key} className={x.state}>
                <b>{t(`step.${x.key}.${x.state}`)}</b>
                <span>
                  {[
                    x.at ? formatDateTime(x.at, i18n.language) : '',
                    bn ? x.by_bn : x.by_en,
                    x.key !== 'sent' && x.days !== null
                      ? t('step.days', { n: localizeDigits(x.days, i18n.language) })
                      : '',
                    x.reason,
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}
      {d.status === 'DRAFT' && can('br.pr.create') && (
        <>
          <Button onClick={() => setEditing(true)}>{t('detail.edit')}</Button>
          <Button type="primary" onClick={() => void run(submit.mutateAsync({ id: d.id }))}>
            {t('detail.submit')}
          </Button>
          <Button danger onClick={() => void run(cancel.mutateAsync({ id: d.id }))}>
            {t('detail.cancel')}
          </Button>
        </>
      )}
      {d.can_approve && (
        <section className="br-out-card">
          <Input
            aria-label={t('detail.comment')}
            placeholder={t('detail.comment')}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
          />
          <Button
            type="primary"
            onClick={() => void run(approve.mutateAsync({ id: d.id, quantities, comment }))}
          >
            {t('detail.approve')}
          </Button>
          <Button onClick={() => void run(back.mutateAsync({ id: d.id, comment }))}>
            {t('detail.sendBack')}
          </Button>
          <Button danger onClick={() => void run(reject.mutateAsync({ id: d.id, comment }))}>
            {t('detail.reject')}
          </Button>
        </section>
      )}
      {['APPROVED_AWAITING_SUPPLY', 'PARTLY_RECEIVED'].includes(d.status) && can('br.pr.close') && (
        <section className="br-out-card">
          <Input
            aria-label={t('detail.closeWhy')}
            placeholder={t('detail.closeWhy')}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <Button danger onClick={() => void run(close.mutateAsync({ id: d.id, reason }))}>
            {t('detail.close')}
          </Button>
        </section>
      )}
    </div>
  );
}
