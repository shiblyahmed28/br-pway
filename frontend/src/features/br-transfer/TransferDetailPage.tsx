import { Qty } from '@/components/ui/Qty';
import { App as AntApp, Button, Input, Popconfirm, Select, Tag } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useParams } from 'react-router';
import {
  useApproveReport,
  useAssignTeam,
  useCancelOrder,
  useClosePaper,
  useDeny,
  printPaper,
  useDispatch,
  usePeople,
  useReady,
  useReceive,
  useRecount,
  useSubmitReport,
  useTransferOrder,
  type OrderLine,
  type TransferOrder,
} from '@/api/brTransfer';
import type { Codes, OtpAsk } from '@/api/brDirectOut';
import { errorText } from '@/api/errors';
import { ErrorState, LoadingState } from '@/components/states';
import { useUploadAttachment } from '@/api/files';
import { PaperList } from '@/features/br-common/PaperList';
import { useMe } from '@/api/me';
import { latinDigits, localizeDigits } from '@/i18n/digits';
import { formatDay } from '@/features/br-common/date';
import { OtpModal } from '@/features/br-store/direct-out/OtpModal';
import { registerBrStoreStrings } from '@/features/br-store/i18n';
import { BR_TRANSFER_NS, registerBrTransferStrings } from './i18n';
import '../br-store/br-store.css';

registerBrTransferStrings();
registerBrStoreStrings(); // the code box is the one of the stock outs

/** Not on the way yet. WAITING_DISPATCH: papers sent before the code of the SSAE replaced the release step. */
const SENDING = ['ORDERED', 'READY', 'WAITING_DISPATCH'];
const RESULTS = ['OK', 'PARTIAL', 'REJECTED'];

/** One transfer: its timeline and the step that is next, shown only to the role that does it. */
export default function TransferDetailPage() {
  const { id } = useParams();
  const { t, i18n } = useTranslation(BR_TRANSFER_NS);
  const { message } = AntApp.useApp();
  const me = useMe();
  const order = useTransferOrder(id);
  const o = order.data;
  const bn = i18n.language === 'bn';
  const num = (v: number | null) => (v === null ? '—' : localizeDigits(v, i18n.language));
  const day = (v: string | null) => formatDay(v, i18n.language);
  const sourcePeople = usePeople(o?.source.key);
  const destPeople = usePeople(o?.destination.key);
  const ready = useReady();
  const dispatch = useDispatch();
  const deny = useDeny();
  const closePaper = useClosePaper();
  const signed = useUploadAttachment('br_transfer.order', id ?? '');
  const cancel = useCancelOrder();
  const assign = useAssignTeam();
  const report = useSubmitReport();
  const upload = useUploadAttachment('br_transfer.inspection', id ?? '');
  const approve = useApproveReport();
  const [carrier, setCarrier] = useState<string | undefined>();
  const [asked, setAsked] = useState<OtpAsk | null>(null);
  const [wrong, setWrong] = useState('');
  const [team, setTeam] = useState<string[]>([]);
  const [result, setResult] = useState('OK');
  const [text, setText] = useState('');
  const [accepted, setAccepted] = useState<Record<string, string>>({});
  if (order.isError) return <ErrorState title={errorText(order.error)} />;
  if (!o) return <LoadingState />;
  const run = async (work: Promise<unknown>, ok: string) => {
    try {
      await work;
      void message.success(ok);
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const sendCode = async (who: string) => {
    setWrong('');
    try {
      setAsked(await ready.mutateAsync({ id: o.id, carrier: who }));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const confirm = async (codes: Codes) => {
    setWrong('');
    try {
      await dispatch.mutateAsync({ id: o.id, codes });
      setAsked(null);
      void message.success(t('detail.dispatched_ok'));
    } catch (error) {
      setWrong(errorText(error));
    }
  };
  const people = (list: typeof sourcePeople.data) =>
    list?.results.map((p) => ({ value: p.id, label: bn ? p.name_bn : p.name_en }));
  const steps: [string, boolean, string][] = [
    [t('detail.ordered'), true, day(o.created_at)],
    [t('detail.dispatched'), Boolean(o.dispatched_at), day(o.dispatched_at)],
    [t('detail.arrived'), Boolean(o.received_at), day(o.received_at)],
  ];
  const inspection = o.inspection ?? null;
  const may = (action: string) => o.actions?.includes(action) ?? false; // told by the server, by store
  return (
    <div className="br-page br-out">
      <p>
        <Link to="/br/transfer">{t('detail.back')}</Link>
      </p>
      <h1>
        {t('detail.title')} {localizeDigits(o.number, i18n.language)}{' '}
        <Tag>{t(`stage.${o.stage}`)}</Tag>
      </h1>
      <p>
        {t('detail.route', {
          from: bn ? o.source.name_bn : o.source.name_en,
          to: bn ? o.destination.name_bn : o.destination.name_en,
        })}
      </p>
      <div className="br-steps" aria-label={t('detail.timeline')}>
        {steps.map(([label, done, when]) => (
          <div key={label} className={`br-step ${done ? 'done' : ''}`}>
            <span className="n">{done ? '✓' : ''}</span>
            <span>
              {label} {when}
            </span>
          </div>
        ))}
      </div>
      <section className="br-out-card">
        <table className="br-out-table">
          <thead>
            <tr>
              <th>{t('detail.item')}</th>
              <th className="num">{t(o.dispatched_at ? 'detail.qty' : 'detail.qtyOrdered')}</th>
              <th className="num">{t('detail.received')}</th>
              <th className="num">{t('detail.short')}</th>
              <th className="num">{t('detail.damaged')}</th>
              <th className="num">{t('detail.returned')}</th>
            </tr>
          </thead>
          <tbody>
            {o.lines.map((l) => (
              <tr key={l.id}>
                <td>
                  {l.item_code} · {bn ? l.item_name_bn : l.item_name_en}
                  {l.reason && <div className="br-out-hint">{l.reason}</div>}
                </td>
                <td className="num">
                  <Qty value={l.qty} unit={l.uom} />
                </td>
                <td className="num">{num(l.qty_received)}</td>
                <td className="num">{num(l.qty_short)}</td>
                <td className="num">{num(l.qty_damaged)}</td>
                <td className="num">{num(l.qty_returned)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div>
          {t('detail.orderNo')}: {localizeDigits(o.order_no || '—', i18n.language)} ·{' '}
          {t('detail.challan')}: {localizeDigits(o.challan_no || '—', i18n.language)} ·{' '}
          {t('detail.gatePass')}: {localizeDigits(o.gate_pass_no || '—', i18n.language)}
        </div>
        {o.challan_no && (
          <div className="br-out-actions">
            <Button onClick={() => void printPaper(o.id, 'challan', o.challan_no)}>
              {t('detail.printChallan')}
            </Button>
            <Button onClick={() => void printPaper(o.id, 'gate-pass', o.gate_pass_no)}>
              {t('detail.printGatePass')}
            </Button>
          </div>
        )}
        <div>
          {t('detail.carrier')}: {o.carrier ? (bn ? o.carrier.name_bn : o.carrier.name_en) : '—'}
        </div>
        <div>
          {t('detail.officers')}: {o.officers_bn || o.ordered_by_role} · {t('detail.resolver')}:{' '}
          {bn ? o.resolver_office.name_bn : o.resolver_office.name_en}
        </div>
        {o.closed_by_paper && <div>{t('detail.closedByPaper')}</div>}
        {!inspection && (o.papers?.length ?? 0) > 0 && <PaperList papers={o.papers ?? []} />}
        {o.order_text_bn && (
          <div>
            {t('detail.wording')}: {o.order_text_bn}
          </div>
        )}
        {o.note && (
          <div className="br-out-hint">
            {t('detail.note')}: {o.note}
          </div>
        )}
      </section>
      {SENDING.includes(o.stage) && may('dispatch') && (
        <section className="br-out-card">
          <Select
            style={{ minWidth: 240, marginInlineEnd: 8 }}
            aria-label={t('detail.carrier')}
            placeholder={t('detail.carrier')}
            value={carrier ?? o.carrier?.id}
            onChange={setCarrier}
            options={people(sourcePeople.data)}
          />
          <Button
            type="primary"
            loading={ready.isPending}
            disabled={!(carrier ?? o.carrier?.id)}
            onClick={() => void sendCode((carrier ?? o.carrier?.id) as string)}
          >
            {t(o.stage === 'READY' ? 'detail.codeAgain' : 'detail.ready')}
          </Button>
          <p className="br-out-hint">{t('detail.readyHint')}</p>
        </section>
      )}
      {o.stage === 'READY' && may('deny') && (
        <Popconfirm
          title={t('detail.denySure')}
          onConfirm={() => void run(deny.mutateAsync({ id: o.id }), t('detail.denied'))}
        >
          <Button danger>{t('detail.deny')}</Button>
        </Popconfirm>
      )}
      {asked && (
        <OtpModal
          ask={asked}
          error={wrong}
          busy={dispatch.isPending}
          onConfirm={(codes) => void confirm(codes)}
          onLater={() => setAsked(null)}
        />
      )}
      {o.stage === 'IN_TRANSIT' && o.closes_by_paper && may('dispatch') && (
        <section className="br-out-card">
          <h3>{t('detail.paperTitle')}</h3>
          <p className="br-out-hint">{t('detail.paperHint')}</p>
          <input
            type="file"
            accept="image/*,application/pdf"
            aria-label={t('detail.paper')}
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = '';
              if (file)
                void run(
                  signed.mutateAsync(file).then(() => order.refetch()),
                  t('detail.paperAdded'),
                );
            }}
          />
          <Button
            type="primary"
            loading={signed.isPending || closePaper.isPending}
            disabled={(o.papers?.length ?? 0) === 0}
            onClick={() => void run(closePaper.mutateAsync({ id: o.id }), t('detail.done'))}
          >
            {t('detail.closePaper')}
          </Button>
        </section>
      )}
      {o.inspection_required && o.stage === 'IN_TRANSIT' && may('inspect') && (
        <section className="br-out-card">
          <Select
            style={{ minWidth: 280 }}
            mode="multiple"
            aria-label={t('detail.team')}
            placeholder={t('detail.team')}
            value={team}
            onChange={setTeam}
            options={people(destPeople.data)}
          />
          <Button
            disabled={team.length === 0}
            onClick={() => void run(assign.mutateAsync({ id: o.id, team }), t('detail.done'))}
          >
            {t('detail.assign')}
          </Button>
        </section>
      )}
      {o.stage === 'INSPECTION' && inspection && (
        <section className="br-out-card">
          <Tag>{t(`inspection.${inspection.status}`)}</Tag>
          {inspection.status === 'ASSIGNED' && may('inspect') && (
            <>
              <Select
                style={{ minWidth: 200 }}
                aria-label={t('detail.result')}
                value={result}
                onChange={setResult}
                options={RESULTS.map((r) => ({ value: r, label: t(`result.${r}`) }))}
              />
              <Input.TextArea
                aria-label={t('detail.report')}
                value={text}
                onChange={(e) => setText(e.target.value)}
              />
              {result === 'PARTIAL' &&
                o.lines.map((l) => {
                  const label = t('detail.acceptedOf', {
                    item: bn ? l.item_name_bn : l.item_name_en,
                  });
                  return (
                    <label className="br-out-field" key={l.id}>
                      <span>{label}</span>
                      <Input
                        aria-label={label}
                        value={accepted[l.id] ?? localizeDigits(l.qty, i18n.language)}
                        onChange={(e) => setAccepted({ ...accepted, [l.id]: e.target.value })}
                      />
                    </label>
                  );
                })}
              <label className="br-out-field">
                <span>{t('detail.papers')}</span>
                <input
                  type="file"
                  accept="image/*,application/pdf"
                  aria-label={t('detail.papers')}
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    e.target.value = '';
                    if (file)
                      void run(
                        upload.mutateAsync(file).then(() => order.refetch()),
                        t('detail.paperAdded'),
                      );
                  }}
                />
              </label>
              <Button
                loading={upload.isPending || report.isPending}
                onClick={() =>
                  void run(
                    report.mutateAsync({
                      id: o.id,
                      result,
                      report: text,
                      ...(result === 'PARTIAL'
                        ? {
                            lines: o.lines.map((l) => ({
                              line: l.id,
                              accepted_qty: accepted[l.id] ?? String(l.qty),
                            })),
                          }
                        : {}),
                    }),
                    t('detail.done'),
                  )
                }
              >
                {t('detail.submitReport')}
              </Button>
            </>
          )}
          {(inspection.papers?.length ?? 0) > 0 && <PaperList papers={inspection.papers ?? []} />}
          {inspection.status === 'SUBMITTED' && (
            <>
              <div>
                {t(`result.${inspection.result}`)}: {inspection.report}
              </div>
              {may('inspect_approve') && inspection.reported_by !== me.data?.id && (
                <Button
                  onClick={() => void run(approve.mutateAsync({ id: o.id }), t('detail.done'))}
                >
                  {t('detail.approveReport')}
                </Button>
              )}
            </>
          )}
        </section>
      )}
      {(o.stage === 'IN_TRANSIT' || o.stage === 'INSPECTION') &&
        may('receive') &&
        !o.closes_by_paper && <CountBox order={o} />}
      {o.stage === 'SHORTAGE' && may('recount') && <RecountBox order={o} />}
      {SENDING.includes(o.stage) && may('cancel') && (
        <Button
          danger
          onClick={() => void run(cancel.mutateAsync({ id: o.id }), t('detail.cancelled'))}
        >
          {t('detail.cancel')}
        </Button>
      )}
    </div>
  );
}

/** "Received good" starts at what was sent, so a correct delivery is one click. */
function CountBox({ order: o }: { order: TransferOrder }) {
  const { t, i18n } = useTranslation(BR_TRANSFER_NS);
  const { message } = AntApp.useApp();
  const receive = useReceive();
  const [typed, setTyped] = useState<
    Record<string, { good?: string; damaged?: string; reason?: string }>
  >({});
  const waiting = o.inspection_required && o.inspection?.status !== 'APPROVED';
  const num = (v: number) => localizeDigits(v, i18n.language);
  const rows = o.lines.map((l) => {
    const cap = l.accepted_qty ?? l.qty; // what an inspection refused goes back
    const own = typed[l.id] ?? {};
    const good = latinDigits(own.good ?? String(cap));
    const damaged = latinDigits(own.damaged ?? '0');
    const missing = Number((cap - Number(good) - Number(damaged)).toFixed(3));
    return { line: l, cap, own, good, damaged, missing, reason: own.reason ?? '' };
  });
  const set = (l: OrderLine, part: { good?: string; damaged?: string; reason?: string }) =>
    setTyped({ ...typed, [l.id]: { ...typed[l.id], ...part } });
  const send = async () => {
    try {
      await receive.mutateAsync({
        id: o.id,
        lines: rows.map((r) => ({
          line: r.line.id,
          qty_good: r.good,
          qty_damaged: r.damaged,
          reason: Number(r.good) < r.cap ? r.reason : '',
        })),
      });
      void message.success(t('detail.received_ok'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <section className="br-out-card">
      <h3>{t('detail.countTitle')}</h3>
      {waiting && <p className="br-out-hint">{t('detail.inspectionPending')}</p>}
      <table className="br-out-table">
        <thead>
          <tr>
            <th>{t('detail.item')}</th>
            <th className="num">{t('detail.qty')}</th>
            <th className="num">{t('detail.good')}</th>
            <th className="num">{t('detail.damaged')}</th>
            <th className="num">{t('detail.short')}</th>
            <th>{t('detail.reason')}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const item = i18n.language === 'bn' ? r.line.item_name_bn : r.line.item_name_en;
            const off = Number(r.good) < r.cap;
            return (
              <tr key={r.line.id}>
                <td>{item}</td>
                <td className="num">{num(r.cap)}</td>
                <td className="num">
                  <Input
                    aria-label={t('detail.goodOf', { item })}
                    style={{ width: 100 }}
                    disabled={waiting}
                    value={r.own.good ?? num(r.cap)}
                    onChange={(e) => set(r.line, { good: e.target.value })}
                  />
                </td>
                <td className="num">
                  <Input
                    aria-label={t('detail.damagedOf', { item })}
                    style={{ width: 100 }}
                    disabled={waiting}
                    value={r.own.damaged ?? num(0)}
                    onChange={(e) => set(r.line, { damaged: e.target.value })}
                  />
                </td>
                <td className="num">{r.missing > 0 ? num(r.missing) : '—'}</td>
                <td>
                  {/* always there: a box that appears would push the others aside while somebody types */}
                  <Input
                    aria-label={t('detail.reasonOf', { item })}
                    disabled={waiting || !off}
                    value={off ? r.reason : ''}
                    onChange={(e) => set(r.line, { reason: e.target.value })}
                  />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="br-out-hint">{t('detail.countHint')}</p>
      <Button
        type="primary"
        disabled={waiting}
        loading={receive.isPending}
        onClick={() => void send()}
      >
        {t('detail.receive')}
      </Button>
    </section>
  );
}

/** The officer sent the difference back: what was found since, and what happened. */
function RecountBox({ order: o }: { order: TransferOrder }) {
  const { t, i18n } = useTranslation(BR_TRANSFER_NS);
  const { message } = AntApp.useApp();
  const recount = useRecount();
  const [found, setFound] = useState<Record<string, string>>({});
  const [reason, setReason] = useState('');
  const send = async () => {
    try {
      await recount.mutateAsync({
        id: o.id,
        reason,
        lines: Object.entries(found)
          .filter(([, qty]) => qty)
          .map(([line, qty_found]) => ({ line, qty_found })),
      });
      void message.success(t('detail.done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <section className="br-out-card">
      <h3>{t('detail.recountTitle')}</h3>
      <p className="br-out-hint">{t('detail.recountHint')}</p>
      {o.lines
        .filter((l) => l.qty_short + l.qty_damaged > 0)
        .map((l) => {
          const item = i18n.language === 'bn' ? l.item_name_bn : l.item_name_en;
          return (
            <label className="br-out-field" key={l.id}>
              <span>
                {t('detail.foundOf', { item })} (
                {localizeDigits(l.qty_short + l.qty_damaged, i18n.language)})
              </span>
              <Input
                aria-label={t('detail.foundOf', { item })}
                value={found[l.id] ?? ''}
                onChange={(e) => setFound({ ...found, [l.id]: e.target.value })}
              />
            </label>
          );
        })}
      <label className="br-out-field">
        <span>{t('detail.recountReason')}</span>
        <Input
          aria-label={t('detail.recountReason')}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
      </label>
      <Button
        type="primary"
        disabled={!reason.trim()}
        loading={recount.isPending}
        onClick={() => void send()}
      >
        {t('detail.recount')}
      </Button>
    </section>
  );
}
