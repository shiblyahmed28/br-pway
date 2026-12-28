import { App as AntApp, Popconfirm } from 'antd';
import { Link, Navigate, useParams } from 'react-router';
import { useMobileReq } from '@/api/brMobile';
import { useReqStep } from '@/api/brRequisitions';
import { errorText } from '@/api/errors';
import { useStatusWords } from '@/features/br-common/ReqStatus';
import { MIcon } from './MIcon';
import { Head, ListState, Note } from './parts';
import { useWords } from './words';

/** Screen 5: a request followed like a parcel. */
export default function TrackPage() {
  const { id = '' } = useParams();
  const { t, pick, digits, qty } = useWords();
  const words = useStatusWords();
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
  const ended = ['REJECTED', 'CANCELLED', 'EXPIRED'].includes(d.state);
  const approved = ['APPROVED', 'PARTIALLY_ISSUED', 'COMPLETED'].includes(d.state);
  const less = approved ? d.lines.filter((l) => Number(l.approved) < Number(l.asked)) : [];
  const issued = d.issues.some((x) => !x.reversed);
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
            {d.status.map((x, i) => (
              <li key={i} className={x.state === 'part' ? 'now' : x.state}>
                <i>
                  <MIcon name={x.key === 'ready' ? 'box' : 'check'} size={14} />
                </i>
                <b>{words(x).title}</b>
                <small>{words(x).small}</small>
              </li>
            ))}
          </ol>
        )}
        {!ended && less.length > 0 && <Note>{t('track.less')}</Note>}
        {d.split.map((x) => (
          <Link key={x.id} to={`/m/requests/${x.id}`} className="br-m-btn out">
            {t('track.split', { no: digits(x.number) })}
          </Link>
        ))}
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
        {issued && (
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
