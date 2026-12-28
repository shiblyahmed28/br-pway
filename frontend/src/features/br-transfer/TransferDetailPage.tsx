import { App as AntApp, Button, Input, Select, Tag } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useParams } from 'react-router';
import {
  useApproveReport,
  useAssignTeam,
  useCancelOrder,
  printPaper,
  useDispatch,
  usePeople,
  useReceive,
  useSubmitReport,
  useTransferOrder,
  type TransferOrder,
} from '@/api/brTransfer';
import { errorText } from '@/api/errors';
import { ErrorState, LoadingState } from '@/components/states';
import { useUploadAttachment } from '@/api/files';
import { PaperList } from '@/features/br-common/PaperList';
import { useMe } from '@/api/me';
import { localizeDigits } from '@/i18n/digits';
import { formatDay } from '@/features/br-common/date';
import { BR_TRANSFER_NS, registerBrTransferStrings } from './i18n';
import '../br-store/br-store.css';

registerBrTransferStrings();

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
  const dispatch = useDispatch();
  const receive = useReceive();
  const cancel = useCancelOrder();
  const assign = useAssignTeam();
  const report = useSubmitReport();
  const upload = useUploadAttachment('br_transfer.inspection', id ?? '');
  const approve = useApproveReport();
  const [carrier, setCarrier] = useState<string | undefined>();
  const [got, setGot] = useState('');
  const [reason, setReason] = useState('');
  const [team, setTeam] = useState<string[]>([]);
  const [result, setResult] = useState('OK');
  const [text, setText] = useState('');
  const [accepted, setAccepted] = useState('');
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
        {t('detail.title')} {o.number} <Tag>{t(`stage.${o.stage}`)}</Tag>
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
        <div>
          {t('detail.item')}: {o.item_code} · {bn ? o.item_name_bn : o.item_name_en}
        </div>
        <div>
          {t(o.dispatched_at ? 'detail.qty' : 'detail.qtyOrdered')}: {num(o.qty)} {o.uom} ·{' '}
          {t('detail.received')}: {num(o.qty_received)} · {t('detail.shortage')}:{' '}
          {num(o.shortage_qty)} · {t('detail.returned')}: {num(o.qty_returned)}
        </div>
        <div>
          {t('detail.challan')}: {o.challan_no || '—'} · {t('detail.gatePass')}:{' '}
          {o.gate_pass_no || '—'}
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
          {t('detail.orderedBy')}: {o.ordered_by_role} · {t('detail.resolver')}:{' '}
          {bn ? o.resolver_office.name_bn : o.resolver_office.name_en}
        </div>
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
      {o.stage === 'ORDERED' && may('dispatch') && (
        <section className="br-out-card">
          <Select
            style={{ minWidth: 240 }}
            aria-label={t('detail.carrier')}
            placeholder={t('detail.carrier')}
            value={carrier ?? o.carrier?.id}
            onChange={setCarrier}
            options={people(sourcePeople.data)}
          />
          <Button
            type="primary"
            disabled={!(carrier ?? o.carrier?.id)}
            onClick={() =>
              void run(
                dispatch.mutateAsync({ id: o.id, carrier: (carrier ?? o.carrier?.id) as string }),
                t('detail.dispatched_ok'),
              )
            }
          >
            {t('detail.dispatch')}
          </Button>
        </section>
      )}
      {o.stage === 'WAITING_DISPATCH' && <p className="br-out-hint">{t('detail.waiting')}</p>}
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
              {result === 'PARTIAL' && (
                <Input
                  aria-label={t('detail.accepted')}
                  value={accepted}
                  onChange={(e) => setAccepted(e.target.value)}
                />
              )}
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
                      ...(result === 'PARTIAL' ? { accepted_qty: accepted } : {}),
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
      {(o.stage === 'IN_TRANSIT' || o.stage === 'INSPECTION') && may('receive') && (
        <ReceiveBox
          order={o}
          got={got}
          reason={reason}
          setGot={setGot}
          setReason={setReason}
          onReceive={() =>
            void run(
              receive.mutateAsync({
                id: o.id,
                qty_received: got || String(o.qty),
                ...(reason ? { shortage_reason: reason } : {}),
              }),
              t('detail.received_ok'),
            )
          }
          label={{
            receive: t('detail.receive'),
            qty: t('detail.qtyReceived'),
            reason: t('detail.shortageReason'),
            pending: t('detail.inspectionPending'),
          }}
        />
      )}
      {o.shortage_reason && (
        <p className="br-out-hint">
          {t('detail.shortage')}: {o.shortage_reason}
        </p>
      )}
      {['ORDERED', 'WAITING_DISPATCH'].includes(o.stage) && may('cancel') && (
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

function ReceiveBox(props: {
  order: TransferOrder;
  got: string;
  reason: string;
  setGot: (v: string) => void;
  setReason: (v: string) => void;
  onReceive: () => void;
  label: { receive: string; qty: string; reason: string; pending: string };
}) {
  const { order: o, label } = props;
  const waiting = o.inspection_required && o.inspection?.status !== 'APPROVED';
  const cap = o.inspection?.status === 'APPROVED' ? (o.inspection.accepted_qty ?? o.qty) : o.qty; // what may arrive
  return (
    <section className="br-out-card">
      {waiting && <p className="br-out-hint">{label.pending}</p>}
      <Input
        aria-label={label.qty}
        placeholder={String(cap)}
        value={props.got}
        onChange={(e) => props.setGot(e.target.value)}
      />
      <Input
        aria-label={label.reason}
        placeholder={label.reason}
        value={props.reason}
        onChange={(e) => props.setReason(e.target.value)}
      />
      <Button type="primary" disabled={waiting} onClick={props.onReceive}>
        {label.receive}
      </Button>
    </section>
  );
}
