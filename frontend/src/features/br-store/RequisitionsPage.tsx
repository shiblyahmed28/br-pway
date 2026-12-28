import { App as AntApp, Button, Input, Popconfirm, Select, Tabs } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import { Link } from 'react-router';
import type { Codes, OtpAsk } from '@/api/brDirectOut';
import {
  printIssueChallan,
  useForwardTargets,
  useReq,
  useReqList,
  useReqStep,
} from '@/api/brRequisitions';
import type { ReqDoc, ReqRow, ReqState, ReqStep, ReqTab } from '@/api/brRequisitions';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { ErrorState, LoadingState } from '@/components/states';
import { useStatusWords } from '@/features/br-common/ReqStatus';
import { formatQty } from '@/i18n/decimal';
import { localizeDigits } from '@/i18n/digits';
import { DoneModal } from './direct-out/DoneModal';
import { OtpModal } from './direct-out/OtpModal';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import { LimitText } from './LimitText';
import { ReturnRows } from './returns/ReturnRows';
import { ReversalButton } from './returns/ReversalButton';
import { NewRequisition } from './requisition/NewRequisition';
import './br-store.css';

registerBrStoreStrings();

const TABS: Exclude<ReqTab, 'issued'>[] = ['pending', 'to_issue', 'done', 'closed', 'draft'];
const OPEN: ReqState[] = ['APPROVED', 'PARTIALLY_ISSUED'];

/** Requisitions (docs/mockup/theme.html#reqs): tabs with counts, the list and the detail with its actions. */
export default function RequisitionsPage() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const [tab, setTab] = useState<ReqTab>('pending');
  const [picked, setPicked] = useState<string | undefined>(
    useSearchParams()[0].get('id') ?? undefined, // from a message
  );
  const [find, setFind] = useState('');
  const [writing, setWriting] = useState(false);
  const can = useCan();
  const [via, setVia] = useState<'APP' | 'OFFICE' | undefined>();
  const list = useReqList(tab);
  const counts = list.data?.counts;
  const bn = i18n.language === 'bn';
  const needle = find.trim().toLowerCase();
  const rows = (list.data?.results ?? []).filter(
    (r) =>
      (!via || r.via === via) &&
      (!needle || `${r.number} ${r.requester_bn} ${r.requester_en}`.toLowerCase().includes(needle)),
  );
  return (
    <div className="br-page br-out">
      <h1>{t('req.title')}</h1>
      <p>{t('req.subtitle')}</p>
      {can('br.req.raise_for') && !writing && (
        <Button type="primary" onClick={() => setWriting(true)}>
          {t('req.new.title')}
        </Button>
      )}
      {writing && (
        <NewRequisition
          onClose={() => setWriting(false)}
          onDone={(made) => {
            setWriting(false);
            setTab(made.state === 'DRAFT' ? 'draft' : 'pending');
            setPicked(made.id);
          }}
        />
      )}
      <Tabs
        activeKey={tab}
        onChange={(k) => {
          setTab(k as ReqTab);
          setPicked(undefined);
        }}
        items={TABS.map((k) => ({
          key: k,
          label: `${t(`req.tabs.${k}`)} (${localizeDigits(counts?.[k] ?? 0, i18n.language)})`,
        }))}
      />
      <div className="br-req-grid">
        <div className="br-out-card">
          <div className="br-req-filters">
            <Input
              allowClear
              aria-label={t('req.search')}
              placeholder={t('req.search')}
              value={find}
              onChange={(e) => setFind(e.target.value)}
            />
            <Select
              allowClear
              aria-label={t('req.col.via')}
              placeholder={t('req.allVia')}
              value={via}
              onChange={setVia}
              options={(['APP', 'OFFICE'] as const).map((v) => ({
                value: v,
                label: t(`req.via.${v}`),
              }))}
            />
          </div>
          {list.isLoading && <LoadingState />}
          {rows.length === 0 && !list.isLoading && <p>{t('req.empty')}</p>}
          <table className="br-out-table">
            <tbody>
              {rows.map((r: ReqRow) => (
                <tr
                  key={r.id}
                  className={r.id === picked ? 'br-req-on' : ''}
                  onClick={() => setPicked(r.id)}
                  data-testid={`req-row-${r.number}`}
                >
                  <td>
                    <b>{localizeDigits(r.number, i18n.language)}</b>
                  </td>
                  <td>{bn ? r.requester_bn : r.requester_en}</td>
                  <td>{t(`req.via.${r.via}`)}</td>
                  <td>{t(`req.state.${r.state}`)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div>
          {picked ? <Detail key={picked} id={picked} onOpen={setPicked} /> : <p>{t('req.pick')}</p>}
        </div>
      </div>
    </div>
  );
}

function Detail({ id, onOpen }: { id: string; onOpen: (id: string) => void }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const doc = useReq(id);
  const step = useReqStep();
  const [qty, setQty] = useState<Record<number, string>>({});
  const [comment, setComment] = useState('');
  const [asked, setAsked] = useState<OtpAsk | null>(null);
  const [wrong, setWrong] = useState('');
  const [made, setMade] = useState<ReqDoc['made']>();
  const words = useStatusWords();
  const [to, setTo] = useState<string | undefined>();
  const d = doc.data;
  const targets = useForwardTargets(id, Boolean(d?.can_approve));
  if (doc.isError) return <ErrorState title={errorText(doc.error)} />;
  if (!d) return <LoadingState />;
  const bn = i18n.language === 'bn';
  const num = (v: number) => localizeDigits(v, i18n.language);
  const run = async (name: ReqStep, body?: Record<string, unknown>) => {
    try {
      await step.mutateAsync({ id, step: name, body });
      setQty({});
      void message.success(t('req.msg.ok'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const confirm = async (codes: Codes) => {
    const out = await step.mutateAsync({ id, step: 'confirm', body: { codes } });
    setAsked(null);
    setMade(out.made);
  };
  const start = async () => {
    setWrong('');
    try {
      const { otp } = await step.mutateAsync({ id, step: 'otp' });
      if (otp?.otp_required) setAsked(otp);
      else await confirm({});
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const quantities = () =>
    Object.fromEntries(
      d.lines
        .filter((l) => qty[l.line_no] !== undefined && qty[l.line_no] !== '')
        .map((l) => [String(l.line_no), qty[l.line_no]]),
    ) as Record<string, string>;
  const canIssue = OPEN.includes(d.state) && d.can_hand_out;
  return (
    <div className="br-out-card" data-testid="req-detail">
      <h2>
        {localizeDigits(d.number, i18n.language)} · {t(`req.state.${d.state}`)}
      </h2>
      <p>
        {t('req.d.requester')}: {bn ? d.requester_bn : d.requester_en} · {t('req.d.via')}:{' '}
        {t(`req.via.${d.via}`)}
        {d.gang && ` · ${t('req.d.gang')} ${localizeDigits(d.gang, i18n.language)}`}
        {d.collector &&
          ` · ${t('req.d.collector')}: ${bn ? d.collector.name_bn : d.collector.name_en}`}
      </p>
      {d.split.length > 0 && (
        <p>
          {t('req.split.title')}{' '}
          {d.split.map((x) => (
            <Button key={x.id} type="link" size="small" onClick={() => onOpen(x.id)}>
              {localizeDigits(x.number, i18n.language)} · {t(`req.state.${x.state}`)}
            </Button>
          ))}
          <span className="br-out-hint">{t('req.split.hint')}</span>
        </p>
      )}
      {d.work.description && (
        <p>
          {t('req.d.work')}: {bn ? d.work.work_type_bn : d.work.work_type_en} · {d.work.description}
        </p>
      )}
      <table className="br-out-table">
        <thead>
          <tr>
            <th>{t('req.lines.item')}</th>
            <th className="num">{t('req.lines.asked')}</th>
            <th className="num">{t('req.lines.stock')}</th>
            <th className="num">
              {d.can_approve ? t('req.lines.approve') : canIssue ? t('req.lines.issueNow') : ''}
            </th>
            <th className="num">{t('req.lines.issued')}</th>
            <th className="num">{t('req.lines.returned')}</th>
          </tr>
        </thead>
        <tbody>
          {d.lines.map((l) => (
            <tr key={l.line_no}>
              <td>
                {l.item_code} · {bn ? l.item_name_bn : l.item_name_en}
                {l.short && (
                  <div className="br-out-hint">
                    {t('req.lines.short', { n: num(l.short_qty ?? 0) })}{' '}
                    <Link
                      to={`/br/transfer?${new URLSearchParams({
                        item: l.item,
                        qty: String(l.short_qty ?? 0),
                        office: d.office,
                        requisition: d.number,
                        reason: d.number,
                      }).toString()}`}
                    >
                      {t('req.lines.transfer')}
                    </Link>
                  </div>
                )}
                <LimitText check={l.limit} />
                {l.limit?.over && d.can_approve && (
                  <div className="br-out-hint">
                    {t('limit.goesUp')}{' '}
                    {Number(l.limit.left) > 0 && (
                      <Button
                        size="small"
                        aria-label={`${t('limit.cut', { n: num(Number(l.limit.left)) })} ${l.item_code}`}
                        onClick={() =>
                          setQty({ ...qty, [l.line_no]: String(Number(l.limit?.left)) })
                        }
                      >
                        {t('limit.cut', { n: num(Number(l.limit.left)) })}
                      </Button>
                    )}
                  </div>
                )}
                {l.entitlement.map((e, i) => (
                  <div className="br-out-hint" key={i}>
                    {t('req.lines.entitlement', {
                      used: num(Number(e.used)),
                      allowed: num(Number(e.allowed)),
                      period: e.period.toLowerCase(),
                    })}
                  </div>
                ))}
              </td>
              <td className="num">{num(l.asked)}</td>
              <td className="num">
                {l.free !== null ? num(l.free) : l.level ? t(`req.lines.level.${l.level}`) : '—'}
              </td>
              <td className="num">
                {(d.can_approve || canIssue) && (
                  <Input
                    aria-label={`${t(d.can_approve ? 'req.lines.approve' : 'req.lines.issueNow')} ${l.item_code}`}
                    style={{ width: 90 }}
                    placeholder={num(
                      d.can_approve
                        ? Number(l.approved)
                        : Number(
                            d.ready?.quantities[l.line_no] ?? Math.max(l.approved - l.issued, 0),
                          ),
                    )}
                    value={qty[l.line_no] ?? ''}
                    onChange={(e) => setQty({ ...qty, [l.line_no]: e.target.value })}
                  />
                )}
              </td>
              <td className="num">{num(l.issued)}</td>
              <td className="num">{num(l.returned)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {d.can_approve && (
        <div>
          <Input.TextArea
            aria-label={t('req.act.comment')}
            placeholder={t('req.act.comment')}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
          />
          <div className="br-out-actions">
            <Button
              type="primary"
              onClick={() => void run('approve', { quantities: quantities(), comment })}
            >
              {t('req.act.approve')}
            </Button>
            <Button onClick={() => void run('send-back', { comment })}>
              {t('req.act.sendBack')}
            </Button>
            <Button danger onClick={() => void run('reject', { comment })}>
              {t('req.act.reject')}
            </Button>
            {(targets.data?.length ?? 0) > 0 && (
              <>
                <Select
                  aria-label={t('req.act.forwardTo')}
                  style={{ minWidth: 200 }}
                  placeholder={t('req.act.forwardTo')}
                  value={to}
                  onChange={setTo}
                  options={targets.data?.map((u) => ({ value: u.id, label: u.name }))}
                />
                <Button onClick={() => void run('forward', { to, comment })}>
                  {t('req.act.forward')}
                </Button>
              </>
            )}
          </div>
        </div>
      )}
      {canIssue && (
        <div className="br-out-actions">
          <Button
            type={d.ready ? 'default' : 'primary'}
            disabled={
              step.isPending || (d.ready !== null && Object.keys(quantities()).length === 0)
            }
            onClick={() => void run('ready', { quantities: quantities() })}
          >
            {t(d.ready ? 'req.act.readyAgain' : 'req.act.ready')}
          </Button>
        </div>
      )}
      {d.ready && (canIssue || d.in_charge) && (
        <div data-testid="req-ready">
          <h3>{t('req.issues.ready')}</h3>
          <ul>
            {d.lines
              .filter((l) => d.ready?.quantities[l.line_no])
              .map((l) => (
                <li key={l.line_no}>
                  {l.item_code} · {bn ? l.item_name_bn : l.item_name_en} ·{' '}
                  {formatQty(d.ready?.quantities[l.line_no] ?? '', i18n.language, l.uom)} {l.uom}
                </li>
              ))}
          </ul>
          <div className="br-out-actions">
            {canIssue && (
              <Button type="primary" disabled={step.isPending} onClick={() => void start()}>
                {t('req.act.code')}
              </Button>
            )}
            {d.in_charge && (
              <Popconfirm title={t('req.act.denySure')} onConfirm={() => void run('deny')}>
                <Button danger disabled={step.isPending}>
                  {t('req.act.deny')}
                </Button>
              </Popconfirm>
            )}
          </div>
        </div>
      )}
      {asked && (
        <OtpModal
          ask={asked}
          error={wrong}
          busy={step.isPending}
          onConfirm={(codes) => {
            setWrong('');
            confirm(codes).catch((e: unknown) => setWrong(errorText(e)));
          }}
          onLater={() => setAsked(null)}
        />
      )}
      {made && (
        <DoneModal
          id={made.id}
          challan={made.challan_no}
          waiting={null}
          split={false}
          onDone={() => setMade(undefined)}
        />
      )}
      <ReturnRows rows={d.returns ?? []} />
      {d.issues.length > 0 && (
        <div>
          <h3>{t('req.issues.title')}</h3>
          {d.issues.map((i) => (
            <p key={i.id}>
              {t('req.issues.challan')} <b>{localizeDigits(i.challan_no, i18n.language)}</b>{' '}
              <Button
                size="small"
                aria-label={`${t('req.issues.print')} ${i.challan_no}`}
                onClick={() =>
                  void printIssueChallan(i.id, i.challan_no).catch((e: unknown) =>
                    message.error(errorText(e)),
                  )
                }
              >
                {t('req.issues.print')}
              </Button>{' '}
              <ReversalButton
                kind="requisition_issue"
                paper={i.id}
                number={i.challan_no}
                reversal={i.reversal}
              />
            </p>
          ))}
        </div>
      )}
      {d.state === 'DRAFT' && (
        <div className="br-out-actions">
          <Button type="primary" onClick={() => void run('submit')}>
            {t('req.act.submit')}
          </Button>
          <Button onClick={() => void run('cancel')}>{t('req.act.cancel')}</Button>
        </div>
      )}
      {d.status.length > 0 && (
        <>
          <h3>{t('req.timeline')}</h3>
          <ol className="br-req-line" aria-label={t('req.timeline')}>
            {d.status.map((x, i) => (
              <li key={i} className={x.state}>
                <b>{words(x).title}</b>
                <span>{words(x).small}</span>
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  );
}
