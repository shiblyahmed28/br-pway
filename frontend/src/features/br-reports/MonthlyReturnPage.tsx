import { App as AntApp, Button, Input, Modal, Select, Tabs, Tag } from 'antd';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  downloadReturn,
  returnPdf,
  useCheckReturn,
  useRemindReturn,
  useAnswerReturn,
  useReopenReturn,
  useReturn,
  useReturns,
  useSubmitReturn,
  type ReturnRow,
  type ReturnStatus,
} from '@/api/brReturns';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { formatDay } from '@/features/br-common/date';
import { localizeDigits } from '@/i18n/digits';
import { BR_REPORTS_NS, registerBrReportsStrings } from './i18n';
import '../br-store/br-store.css';
import './br-reports.css';

registerBrReportsStrings();

const STATUSES: ReturnStatus[] = [
  'DRAFT',
  'CHECKED',
  'SUBMITTED',
  'LOCKED',
  'NOT_SUBMITTED',
  'REOPEN_REQUESTED',
  'REOPENED',
];
const TAG: Record<ReturnStatus, string> = {
  DRAFT: 'default',
  CHECKED: 'blue',
  SUBMITTED: 'green',
  LOCKED: 'green',
  NOT_SUBMITTED: 'red',
  REOPEN_REQUESTED: 'orange',
  REOPENED: 'orange',
};
const STEP: Record<ReturnStatus, number> = {
  DRAFT: 0,
  NOT_SUBMITTED: 0,
  REOPENED: 0,
  CHECKED: 1,
  SUBMITTED: 2,
  REOPEN_REQUESTED: 3,
  LOCKED: 3,
};
const OPEN: ReturnStatus[] = ['DRAFT', 'NOT_SUBMITTED', 'REOPENED'];

const daysLeft = (due: string) =>
  Math.round((new Date(`${due}T00:00:00`).getTime() - new Date().setHours(0, 0, 0, 0)) / 86400000);

/** The preview frame: the paper comes through the API with the user's sign-in, so it is fetched as a blob. */
function Paper({ id, pool }: { id: string; pool: string }) {
  const { t } = useTranslation(BR_REPORTS_NS);
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let made = '';
    let live = true;
    returnPdf(id, pool)
      .then((blob) => {
        if (!live || !blob) return;
        made = URL.createObjectURL(blob);
        setUrl(made);
      })
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
      if (made) URL.revokeObjectURL(made);
    };
  }, [id, pool]);
  if (failed) return <p role="alert">{t('previewFailed')}</p>;
  return url ? (
    <iframe title={t('preview')} src={url} style={{ width: '100%', height: 560, border: 0 }} />
  ) : (
    <p role="status">{t('previewLoading')}</p>
  );
}

function Detail({ row }: { row: ReturnRow }) {
  const { t, i18n } = useTranslation(BR_REPORTS_NS);
  const { message } = AntApp.useApp();
  const can = useCan();
  const detail = useReturn(row.id);
  const check = useCheckReturn();
  const submit = useSubmitReturn();
  const remind = useRemindReturn();
  const reopen = useReopenReturn();
  const answer = useAnswerReturn();
  const [refusing, setRefusing] = useState(false);
  const [why, setWhy] = useState('');
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState('');
  const [tab, setTab] = useState('');
  const num = (v: number) => localizeDigits(v, i18n.language);
  const d = detail.data ?? { ...row, pools: [], will_send_to: [], may_check: false };
  const bn = i18n.language === 'bn';
  const left = daysLeft(d.due_on);
  const signers = [
    ['checkedBy', bn ? d.checked_by_bn : d.checked_by_en, d.checked_at],
    ['submittedBy', bn ? d.submitted_by_bn : d.submitted_by_en, d.submitted_at],
  ] as const;
  const closed = d.status === 'SUBMITTED' || d.status === 'LOCKED';
  const run = async (work: Promise<unknown>) => {
    try {
      await work;
      void message.success(t('done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const name = `BRE1730-${d.office_code}-${d.year}-${String(d.month).padStart(2, '0')}`;
  const pool = tab || d.pools[0]?.code || ''; // the category on the screen
  const people = closed ? d.sent_to : d.will_send_to;
  return (
    <section aria-label={`${d.office_code} ${d.year}-${d.month}`}>
      <ol className="br-steps" aria-label={t('steps.title')}>
        {['draft', 'check', 'submit', 'lock'].map((k, i) => (
          <li
            key={k}
            className={`br-step ${i < STEP[d.status] ? 'done' : i === STEP[d.status] ? 'cur' : ''}`}
          >
            <span className="n">{num(i + 1)}</span>
            <span>{t(`steps.${k}`)}</span>
          </li>
        ))}
      </ol>
      <p>
        <strong>{t('due.title')}:</strong>{' '}
        {closed
          ? t('due.done')
          : left > 0
            ? t('due.left', { n: num(left) })
            : left === 0
              ? t('due.today')
              : t('due.late', { n: num(-left) })}{' '}
        {d.was_late && <Tag color="red">{t('late')}</Tag>}
      </p>
      {d.memo_no ? (
        <p>
          <strong>{t('memoNo')}:</strong> {localizeDigits(d.memo_no, i18n.language)}
        </p>
      ) : null}
      {signers.map(([label, name, at]) =>
        name ? (
          <p key={label}>
            <strong>{t(label)}:</strong> {name}, {formatDay(at, i18n.language)}
          </p>
        ) : null,
      )}
      <p>
        <strong>{closed ? t('recipients.sent') : t('recipients.title')}:</strong>{' '}
        {people.length
          ? people.map((p) => <Tag key={p.user}>{bn ? p.name_bn : p.name_en}</Tag>)
          : t('recipients.none')}
      </p>
      {d.status === 'REOPEN_REQUESTED' && (
        <p role="status">{t('reopen.pending', { reason: d.reopen_reason })}</p>
      )}
      <div className="br-actions">
        {can('br.return.check') && d.may_check && OPEN.includes(d.status) && (
          <Button type="primary" onClick={() => run(check.mutateAsync({ id: d.id }))}>
            {t('actions.check')}
          </Button>
        )}
        {can('br.return.submit') && d.status === 'CHECKED' && (
          <Button type="primary" onClick={() => run(submit.mutateAsync({ id: d.id }))}>
            {t('actions.submit')}
          </Button>
        )}
        {can('br.return.submit') && closed && (
          <Button onClick={() => setAsking(true)}>{t('actions.reopen')}</Button>
        )}
        {!closed && d.status !== 'REOPEN_REQUESTED' && !can('br.return.submit') && (
          <Button onClick={() => run(remind.mutateAsync({ id: d.id }))}>
            {t('actions.remind')}
          </Button>
        )}
        {can('br.return.reopen_approve') && d.status === 'REOPEN_REQUESTED' && (
          <>
            <Button
              type="primary"
              onClick={() => run(answer.mutateAsync({ id: d.id, action: 'APPROVE' }))}
            >
              {t('actions.approveReopen')}
            </Button>
            <Button danger onClick={() => setRefusing(true)}>
              {t('actions.refuseReopen')}
            </Button>
          </>
        )}
        <Button onClick={() => run(downloadReturn(d.id, 'pdf', name))}>{t('actions.pdf')}</Button>
        <Button onClick={() => run(downloadReturn(d.id, 'xlsx', name))}>{t('actions.xlsx')}</Button>
      </div>
      {!detail.data ? (
        <p role="status">{t(detail.isError ? 'figuresFailed' : 'figuresLoading')}</p>
      ) : d.pools.every((p) => p.rows === 0) ? (
        <p>{t('noPools')}</p>
      ) : (
        <Tabs
          activeKey={pool}
          onChange={setTab}
          items={d.pools.map((p) => ({
            key: p.code,
            label: t('pool', { name: bn ? p.name_bn : p.name_en, n: num(p.rows) }),
          }))}
        />
      )}
      {/* one category at a time, drawn again when a step puts a name on it */}
      {(detail.data ?? detail.isError) && (
        <Paper key={`${pool}-${d.status}`} id={d.id} pool={pool} />
      )}
      <Modal
        open={refusing}
        title={t('reopen.refuseTitle')}
        okText={t('actions.refuseReopen')}
        onCancel={() => setRefusing(false)}
        onOk={async () => {
          await run(answer.mutateAsync({ id: d.id, action: 'REJECT', comment: why }));
          setRefusing(false);
          setWhy('');
        }}
      >
        <Input.TextArea
          aria-label={t('reopen.why')}
          placeholder={t('reopen.why')}
          value={why}
          onChange={(e) => setWhy(e.target.value)}
        />
      </Modal>
      <Modal
        open={asking}
        title={t('reopen.title')}
        okText={t('reopen.send')}
        onCancel={() => setAsking(false)}
        onOk={async () => {
          await run(reopen.mutateAsync({ id: d.id, reason }));
          setAsking(false);
          setReason('');
        }}
      >
        <Input.TextArea
          aria-label={t('reopen.reason')}
          placeholder={t('reopen.reason')}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
      </Modal>
    </section>
  );
}

/** Monthly returns: the list with status chips (store and monitoring), and the chosen return with its paper. */
export default function MonthlyReturnPage() {
  const { t, i18n } = useTranslation(BR_REPORTS_NS);
  const [status, setStatus] = useState('');
  const [chosen, setChosen] = useState<string | null>(null);
  const [office, setOffice] = useState('');
  const [month, setMonth] = useState('');
  const detailRef = useRef<HTMLDivElement>(null);
  const list = useReturns({ status, office, month });
  const rows = list.data?.results ?? [];
  const everything = useReturns({}); // the unfiltered list gives the store choices
  const known = new Map((everything.data?.results ?? []).map((r) => [r.office, r]));
  const current = rows.find((r) => r.id === chosen) ?? rows[0];
  const bn = i18n.language === 'bn';
  const num = (v: number) => localizeDigits(v, i18n.language);
  // The paper sits under the list; with a long list (HQ, the admin) it is off screen, so bring it into view on Open.
  useEffect(() => {
    if (chosen) detailRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
  }, [chosen]);
  return (
    <div className="br-page br-out">
      <h1>{t('title')}</h1>
      <p>{t('subtitle')}</p>
      <Select
        aria-label={t('list.status')}
        value={status}
        style={{ minWidth: 220 }}
        onChange={setStatus}
        options={[
          { value: '', label: t('list.all') },
          ...STATUSES.map((s) => ({ value: s, label: t(`status.${s}`) })),
        ]}
      />
      <Select
        aria-label={t('list.office')}
        value={office}
        style={{ minWidth: 220 }}
        onChange={setOffice}
        options={[
          { value: '', label: t('list.allOffices') },
          ...[...known.values()].map((r) => ({
            value: r.office,
            label: bn ? r.office_name_bn : r.office_name_en,
          })),
        ]}
      />
      <Input
        type="month"
        aria-label={t('list.month')}
        value={month}
        style={{ width: 170 }}
        onChange={(e) => setMonth(e.target.value)}
      />
      {list.isError ? (
        <p role="alert">{errorText(list.error)}</p>
      ) : list.isLoading ? (
        <p>{t('list.loading')}</p>
      ) : rows.length === 0 ? (
        <p>{t('list.empty')}</p>
      ) : (
        <table className="br-table">
          <thead>
            <tr>
              <th>{t('list.office')}</th>
              <th>{t('list.month')}</th>
              <th>{t('list.due')}</th>
              <th>{t('list.status')}</th>
              <th>{t('list.sent')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} aria-selected={r.id === current?.id}>
                <td>{bn ? r.office_name_bn : r.office_name_en}</td>
                <td>{`${num(r.year)}-${num(r.month)}`}</td>
                <td>{formatDay(r.due_on, i18n.language)}</td>
                <td>
                  <Tag color={TAG[r.status]}>{t(`status.${r.status}`)}</Tag>
                </td>
                <td>{r.sent_at ? formatDay(r.sent_at, i18n.language) : '—'}</td>
                <td>
                  <Button size="small" onClick={() => setChosen(r.id)}>
                    {t('list.open')}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div ref={detailRef}>{current && <Detail key={current.id} row={current} />}</div>
    </div>
  );
}
