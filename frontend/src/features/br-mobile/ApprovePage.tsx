import { App as AntApp } from 'antd';
import { useState } from 'react';
import { useNavigate, useParams } from 'react-router';
import { useQueryClient } from '@tanstack/react-query';
import { useReq, useReqStep } from '@/api/brRequisitions';
import type { ReqDoc, ReqStep } from '@/api/brRequisitions';
import { useAnswer, useWaiting } from '@/api/brStock';
import type { Waiting } from '@/api/brStock';
import { errorText } from '@/api/errors';
import { PaperList } from '@/features/br-common/PaperList';
import { BR_STORE_NS, registerBrStoreStrings } from '@/features/br-store/i18n';
import { LimitText } from '@/features/br-store/LimitText';
import { PoolChip } from '@/features/br-items/PoolChip';
import { MIcon } from './MIcon';
import { Head, ListState, Note, Pic, Stepper } from './parts';
import { useWords } from './words';

registerBrStoreStrings();

type Answer = 'APPROVE' | 'RETURN' | 'REJECT';

/** Screen 8: one waiting paper. A requisition can be approved for less than was asked. */
export default function ApprovePage() {
  const { id = '' } = useParams();
  const { t } = useWords();
  const waiting = useWaiting(id);
  const requisition = waiting.data?.type === 'requisition' ? waiting.data.document_id : undefined;
  const req = useReq(requisition);
  if (!waiting.data || (requisition && !req.data))
    return (
      <>
        <Head title={t('approve.title')} back="/m/approvals" />
        <div className="br-m-body">
          {waiting.isError ? (
            <p className="br-m-state">{t('approve.gone')}</p>
          ) : (
            <ListState query={requisition ? req : waiting} empty={false} text="" />
          )}
        </div>
      </>
    );
  return req.data ? <Requisition d={req.data} /> : <Paper d={waiting.data} />;
}

function Requisition({ d }: { d: ReqDoc }) {
  const { t, pick, digits, qty, km } = useWords();
  const step = useReqStep();
  const [part, setPart] = useState<Record<number, string>>({});
  const finish = useFinish();
  const answer = (action: Answer, comment: string) => {
    const name: ReqStep =
      action === 'APPROVE' ? 'approve' : action === 'RETURN' ? 'send-back' : 'reject';
    const quantities = Object.fromEntries(
      d.lines.map((l) => [String(l.line_no), part[l.line_no] ?? String(Number(l.approved))]),
    );
    const body = action === 'APPROVE' ? { quantities, comment } : { comment };
    void finish(() => step.mutateAsync({ id: d.id, step: name, body }));
  };
  const short = d.lines.some((l) => l.short);
  return (
    <>
      <Head
        title={t('approve.title')}
        sub={`${digits(d.number)} · ${pick(d.requester_bn, d.requester_en)}`}
        back="/m/approvals"
      />
      <div className="br-m-body">
        <div className="br-m-card">
          <b>{pick(d.work.work_type_bn, d.work.work_type_en)}</b>
          <small>
            {[
              d.gang && t('gang', { n: digits(d.gang) }),
              ...d.work.line_side.map((s) => t(`side.${s}`)),
              km(d.work.km_from, d.work.km_to) &&
                t('kmRange', { km: km(d.work.km_from, d.work.km_to) }),
              d.work.description,
            ]
              .filter(Boolean)
              .join(' · ')}
          </small>
        </div>
        <ul className="br-m-list">
          {d.lines.map((l) => (
            <li key={l.line_no} className="br-m-item">
              <Pic icon={l.short ? 'alert' : 'box'} tone={l.short ? 'gold' : 'green'} />
              <div className="grow">
                <b>{pick(l.item_name_bn, l.item_name_en)}</b>
                <small>
                  {t('approve.asked', { n: qty(l.asked), free: qty(l.free), uom: l.uom })}
                </small>
                <LimitText check={l.limit} />
                {l.limit?.over && Number(l.limit.left) > 0 && (
                  <button
                    type="button"
                    className="br-m-link"
                    onClick={() =>
                      setPart((p) => ({ ...p, [l.line_no]: String(Number(l.limit?.left)) }))
                    }
                  >
                    {t(`${BR_STORE_NS}:limit.cut`, { n: qty(l.limit.left) })}
                  </button>
                )}
              </div>
              <Stepper
                label={pick(l.item_name_bn, l.item_name_en)}
                value={part[l.line_no] ?? String(Number(l.approved))}
                max={l.asked}
                onChange={(v) => setPart((p) => ({ ...p, [l.line_no]: v }))}
              />
            </li>
          ))}
        </ul>
        {short && <Note>{t('approve.short')}</Note>}
        <Answers busy={step.isPending} onAnswer={answer} />
      </div>
    </>
  );
}

function Paper({ d }: { d: Waiting }) {
  const { t, pick, digits, qty } = useWords();
  const answer = useAnswer();
  const finish = useFinish();
  return (
    <>
      <Head
        title={pick(d.type_name_bn, d.type_name_en)}
        sub={[digits(d.number), pick(d.office_name_bn, d.office_name_en)]
          .filter(Boolean)
          .join(' · ')}
        back="/m/approvals"
      />
      <div className="br-m-body">
        <dl className="br-m-card br-m-facts">
          <dt>{t(`${BR_STORE_NS}:approvals.fact.asked_by`)}</dt>
          <dd>{pick(d.requester_bn, d.requester_en)}</dd>
          {d.facts.map((f) => (
            <div key={f.key}>
              <dt>{t(`${BR_STORE_NS}:approvals.fact.${f.key}`)}</dt>
              <dd>{pick(f.value_bn, f.value_en)}</dd>
            </div>
          ))}
        </dl>
        <ul className="br-m-list">
          {d.lines.map((l, i) => (
            <li key={`${l.item_code}-${i}`} className="br-m-item">
              <Pic icon="box" tone="green" />
              <div className="grow">
                <b>{pick(l.item_name_bn, l.item_name_en)}</b>
                <small>{[l.item_code, l.note].filter(Boolean).join(' · ')}</small>
                <small>
                  {l.pool && <PoolChip code={l.pool} />} {l.grade && t(`grade.${l.grade}`)}
                  {(l.to_pool || l.to_grade) && (
                    <>
                      {' → '}
                      {l.to_pool && <PoolChip code={l.to_pool} />}{' '}
                      {l.to_grade && t(`grade.${l.to_grade}`)}
                    </>
                  )}
                </small>
                {l.counted_qty !== undefined && (
                  <small>
                    {t(`${BR_STORE_NS}:approvals.line.system`)} {qty(l.system_qty)} ·{' '}
                    {t(`${BR_STORE_NS}:approvals.line.counted`)} {qty(l.counted_qty)}
                  </small>
                )}
              </div>
              <b>
                {qty(l.qty)} {l.uom}
              </b>
            </li>
          ))}
        </ul>
        {d.papers.length > 0 && <PaperList papers={d.papers} />}
        <Answers
          busy={answer.isPending}
          onAnswer={(action, comment) =>
            void finish(() => answer.mutateAsync({ id: d.id, action, comment }))
          }
        />
      </div>
    </>
  );
}

/** Send the answer, say so, and go back to what still waits. */
function useFinish() {
  const { t } = useWords();
  const { message } = AntApp.useApp();
  const navigate = useNavigate();
  const client = useQueryClient();
  return async (send: () => Promise<unknown>) => {
    try {
      await send();
      await client.invalidateQueries({ queryKey: ['br-inbox'] });
      void message.success(t('approve.done'));
      void navigate('/m/approvals', { replace: true });
    } catch (error) {
      void message.error(errorText(error));
    }
  };
}

function Answers({
  busy,
  onAnswer,
}: {
  busy: boolean;
  onAnswer: (action: Answer, comment: string) => void;
}) {
  const { t } = useWords();
  const [comment, setComment] = useState('');
  const said = comment.trim() !== '';
  return (
    <>
      <input
        className="br-m-field"
        aria-label={t('approve.comment')}
        placeholder={t('approve.comment')}
        maxLength={500}
        value={comment}
        onChange={(e) => setComment(e.target.value)}
      />
      <button
        type="button"
        className="br-m-btn"
        disabled={busy}
        onClick={() => onAnswer('APPROVE', comment)}
      >
        <MIcon name="check" /> {t('approve.yes')}
      </button>
      <div className="br-m-pair">
        <button
          type="button"
          className="br-m-btn out"
          disabled={busy || !said}
          onClick={() => onAnswer('RETURN', comment)}
        >
          {t('approve.back')}
        </button>
        <button
          type="button"
          className="br-m-btn red"
          disabled={busy || !said}
          onClick={() => onAnswer('REJECT', comment)}
        >
          {t('approve.no')}
        </button>
      </div>
      {!said && <small className="br-m-hint">{t('approve.sayWhy')}</small>}
    </>
  );
}
