import { App as AntApp, Popconfirm } from 'antd';
import { Link, Navigate, useParams } from 'react-router';
import { useMobileReq } from '@/api/brMobile';
import { useReqStep } from '@/api/brRequisitions';
import { errorText } from '@/api/errors';
import { formatDateTime } from '@/components/datetime';
import { MIcon } from './MIcon';
import type { MIconName } from './MIcon';
import { Head, ListState, Note } from './parts';
import { useWords } from './words';

/** Screen 5: a request followed like a parcel. */
export default function TrackPage() {
  const { id = '' } = useParams();
  const { t, pick, digits, qty, lang } = useWords();
  const { message } = AntApp.useApp();
  const req = useMobileReq(id);
  const act = useReqStep();
  const d = req.data;
  if (!d)
    return (
      <>
        <Head title={t('track.title')} back="/m/requests" />
        <div className="br-m-body">
          <ListState query={req} empty={false} text="" />
        </div>
      </>
    );
  // a message about a request that waits for this person's own answer
  if (d.can_approve) return <Navigate to={`/m/approve/${id}`} replace />;
  const when = (action: string) => {
    const at = d.timeline.filter((x) => x.action === action).at(-1)?.at;
    return at ? formatDateTime(at, lang) : '';
  };
  const ended = ['REJECTED', 'CANCELLED', 'EXPIRED'].includes(d.state);
  const approved = ['APPROVED', 'PARTIALLY_ISSUED', 'COMPLETED'].includes(d.state);
  const less = approved ? d.lines.filter((l) => Number(l.approved) < Number(l.asked)) : [];
  const issues = d.issues.filter((x) => !x.reversed);
  const readyAt = issues.filter((x) => x.ready_at && !x.collected_at).at(-1)?.ready_at ?? null;
  // everything that was approved was handed out and collected; a part of it is not the end
  const collected = d.state === 'COMPLETED' && d.handing === 'COLLECTED';
  const collectedAt = issues.filter((x) => x.collected_at).at(-1)?.collected_at ?? null;
  const partly = !collected && collectedAt !== null;
  const ready = d.handing === 'READY';
  const steps: { key: string; icon: MIconName; done: boolean; now?: boolean; small: string }[] = [
    {
      key: 'sent',
      icon: 'check',
      done: Boolean(d.submitted_at),
      small: d.submitted_at ? formatDateTime(d.submitted_at, lang) : '',
    },
    {
      key: 'approved',
      icon: 'check',
      done: approved,
      now: d.state === 'PENDING_APPROVAL',
      small: [
        when('approved') || when('incharge_step_skipped'),
        ...less.map((l) => `${pick(l.item_name_bn, l.item_name_en)} ${qty(l.approved)} ${l.uom}`),
      ]
        .filter(Boolean)
        .join(' · '),
    },
    {
      key: 'ready',
      icon: 'box',
      done: collected,
      now: approved && !collected,
      small: ready
        ? `${formatDateTime(readyAt, lang)} · ${t('track.comeToStore')}`
        : approved && !collected
          ? t(partly ? 'track.moreToCome' : 'track.preparing')
          : '',
    },
    {
      key: 'collected',
      icon: 'check',
      done: collected,
      small: collectedAt ? formatDateTime(collectedAt, lang) : t('track.codeHint'),
    },
  ];
  const cancel = async () => {
    try {
      await act.mutateAsync({ id, step: 'cancel' });
      void message.success(t('track.cancelled'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <>
      <Head
        title={digits(d.number)}
        sub={d.lines
          .map((l) => `${pick(l.item_name_bn, l.item_name_en)} ${qty(l.asked)} ${l.uom}`)
          .join(' · ')}
        back="/m/requests"
      />
      <div className="br-m-body">
        {d.state === 'DRAFT' ? (
          <div className="br-m-card br-m-ended" role="status">
            <b>{t(d.decision_comment ? 'track.sentBack' : 'track.notSent')}</b>
            {d.decision_comment && <p>{d.decision_comment}</p>}
          </div>
        ) : ended ? (
          <div className="br-m-card br-m-ended" role="status">
            <b>{t(`status.${d.state.toLowerCase()}`)}</b>
            {d.decision_comment && <p>{d.decision_comment}</p>}
          </div>
        ) : (
          <ol className="br-m-card br-m-track">
            {steps.map((s) => (
              <li key={s.key} className={s.done ? 'done' : s.now ? 'now' : ''}>
                <i>
                  <MIcon name={s.icon} size={14} />
                </i>
                <b>{t(s.key === 'approved' && s.now ? 'track.waiting' : `track.${s.key}`)}</b>
                <small>{s.small}</small>
              </li>
            ))}
          </ol>
        )}
        {!ended && less.length > 0 && <Note>{t('track.less')}</Note>}
        {d.return_requests.map((r) => (
          <Note key={r.id}>
            <MIcon name="ret" size={16} />{' '}
            {pick(
              d.lines.find((l) => l.line_no === r.line_no)?.item_name_bn,
              d.lines.find((l) => l.line_no === r.line_no)?.item_name_en,
            )}{' '}
            {qty(r.qty)}: {t(`returnState.${r.state}`)}
            {r.comment && ` — ${r.comment}`}
          </Note>
        ))}
        {d.state === 'DRAFT' && d.is_writer && (
          <Link to={`/m/requests/${id}/edit`} className="br-m-btn">
            {t('track.change')}
          </Link>
        )}
        {collectedAt && (
          <Link to="/m/return" className="br-m-btn out">
            <MIcon name="ret" size={18} /> {t('tile.return')}
          </Link>
        )}
        {d.office_phone && (
          <a href={`tel:${d.office_phone.replace(/[^\d+]/g, '')}`} className="br-m-btn out">
            <MIcon name="phone" size={18} /> {t('track.call')}
          </a>
        )}
        {d.is_writer && ['DRAFT', 'PENDING_APPROVAL'].includes(d.state) && (
          <Popconfirm title={t('track.cancelAsk')} onConfirm={() => void cancel()}>
            <button type="button" className="br-m-btn red" disabled={act.isPending}>
              {t('track.cancel')}
            </button>
          </Popconfirm>
        )}
      </div>
    </>
  );
}
