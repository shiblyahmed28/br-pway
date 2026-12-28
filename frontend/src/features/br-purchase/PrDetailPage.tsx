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
import { localizeDigits } from '@/i18n/digits';
import { formatDay } from '@/features/br-common/date';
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
  const num = (v: number | null) => (v === null ? '—' : localizeDigits(v, i18n.language));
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
            <th />
          </tr>
        </thead>
        <tbody>
          {d.lines.map((l) => (
            <tr key={l.line_no}>
              <td>
                {l.item_code} · {bn ? l.item_name_bn : l.item_name_en} (
                {t(`pool.${l.pool}`, l.pool)})
              </td>
              <td className="num">{num(l.qty)}</td>
              <td className="num">{num(l.approved_qty)}</td>
              <td className="num">{num(l.qty_received)}</td>
              <td className="num">{num(l.est_rate)}</td>
              <td>
                {editing && <PrForm edit={d} onClose={() => setEditing(false)} />}
                {d.can_approve && (
                  <Input
                    size="small"
                    aria-label={`${t('detail.approveQty')} ${l.item_code}`}
                    placeholder={String(l.qty)}
                    value={cut[l.line_no] ?? ''}
                    onChange={(e) => setCut({ ...cut, [l.line_no]: e.target.value })}
                  />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <ol aria-label={t('detail.timeline')}>
        {d.timeline.map((x, i) => (
          <li key={i}>
            {t(`event.${x.action}`, { defaultValue: x.action })} · {formatDay(x.at, i18n.language)}
          </li>
        ))}
      </ol>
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
