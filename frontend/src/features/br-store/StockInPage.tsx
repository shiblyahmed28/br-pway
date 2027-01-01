import { Unit } from '@/components/ui/Qty';
import { App as AntApp, Button, Input, Modal, Select } from 'antd';
import { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { useReceiveStores } from '@/api/brDirectOut';
import { errorText } from '@/api/errors';
import { useOpenPrLines } from '@/api/brPurchase';
import { useInLookup, useReceipt, useReceivableItems, useSendReceipt } from '@/api/brStockIn';
import type { ReceivableItem, ReceiptDoc, ReceiptFull, ReceiptKind } from '@/api/brStockIn';
import { LoadingState } from '@/components/states';
import { formatNumber } from '@/features/br-common/format';
import { latinDigits, localizeDigits } from '@/i18n/digits';
import { todayInDhaka } from '@/features/br-common/date';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import { isLate, RealDate } from './RealDate';
import './br-store.css';

registerBrStoreStrings();

const KINDS: ReceiptKind[] = [
  'AGAINST_PR',
  'PROJECT',
  'CONTRACT',
  'SECTION_REHAB',
  'RECOVERED',
  'DIRECT',
];
const SOURCED: ReceiptKind[] = ['PROJECT', 'CONTRACT', 'SECTION_REHAB'];
const POOLS = ['IMP', 'SAR', 'CON', 'PET', 'RLF'];
const GRADES = ['NEW', 'SH', 'US'];
const PAPER_SLOTS = ['contract', 'inspection', 'challan'] as const;
const CLOSE = '\u2715';
const TAKA = '\u09F3';

interface Line {
  key: string;
  item: ReceivableItem | null;
  pool: string;
  grade: string;
  qty: string;
  rate: string;
}

let counter = 0;
const newLine = (pool = 'IMP', grade = 'NEW'): Line => ({
  key: `n${counter++}`,
  item: null,
  pool,
  grade,
  qty: '',
  rate: '',
});

const plain = (v: string | null) => (v === null ? '' : String(Number(v)));

const linesOf = (paper: ReceiptFull): Line[] =>
  paper.lines.map((l) => ({
    ...newLine(l.pool, l.grade),
    item: {
      id: l.item,
      code: l.item_code,
      name_bn: l.item_name_bn,
      name_en: l.item_name_en,
      uom: l.uom,
      ft_in: false,
    },
    qty: plain(l.qty),
    rate: plain(l.rate),
  }));

/** The choices, and the paper's own one when it is no longer among them. */
const withOwn = <T extends { id: string }>(all: T[], own: T | null | undefined): T[] =>
  own && !all.some((x) => x.id === own.id) ? [own, ...all] : all;

const value = (l: Line) => {
  const qty = Number(latinDigits(l.qty));
  const rate = Number(latinDigits(l.rate));
  return Number.isFinite(qty) && Number.isFinite(rate) && l.qty && l.rate ? qty * rate : null;
};

/** Stock in (docs/mockup/theme.html#in): where the items came from, the lines with rate and value, the papers. */
export default function StockInPage() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const stores = useReceiveStores();
  const [picked, setPicked] = useState<string | undefined>();
  const [params] = useSearchParams();
  const asked = params.get('paper') ?? undefined;
  const paper = useReceipt(asked);
  // The paper as it was when it was opened: it is read again after the send, and the form must stay then.
  const [opened, setOpened] = useState<ReceiptFull>();
  const fresh = paper.isFetching ? undefined : paper.data;
  if (fresh?.stage === 'DRAFT' && opened?.id !== fresh.id) setOpened(fresh);
  const start = asked && opened?.id === asked ? opened : undefined;
  const office = start?.office ?? picked ?? stores.data?.[0]?.key;
  if (stores.isLoading || (paper.isFetching && !start)) return <LoadingState />;
  if (!office) return <p className="br-cleanup-empty">{t('in.noStore')}</p>;
  const bn = i18n.language === 'bn';
  return (
    <div className="br-page br-out">
      <h1>{t('in.title')}</h1>
      <p>{t('in.subtitle')}</p>
      <p>
        <Link to="/br/in/list">{t('in.list.link')}</Link>
      </p>
      {!start && (stores.data?.length ?? 0) > 1 && (
        <label className="br-out-field" style={{ maxWidth: 360 }}>
          <span>{t('in.store')}</span>
          <Select
            aria-label={t('in.store')}
            value={office}
            onChange={setPicked}
            options={stores.data?.map((s) => ({ value: s.key, label: bn ? s.name_bn : s.name_en }))}
          />
        </label>
      )}
      {start && (
        <div className="br-out-alert info" role="status">
          <div>
            <b>{t('out.correcting.title')}</b>{' '}
            {start.note && t('out.open.reason', { reason: start.note })}
          </div>
          <Link to="/br/in">{t('out.correcting.stop')}</Link>
        </div>
      )}
      <Form key={start?.id ?? office} office={office} {...(start ? { start } : {})} />
    </div>
  );
}

/** `start`: the receipt that was sent back and is corrected here. Its kind stays, its papers stay attached. */
function Form({ office, start }: { office: string; start?: ReceiptFull }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const bn = i18n.language === 'bn';
  const lookup = useInLookup(office);
  const send = useSendReceipt();
  const navigate = useNavigate();
  const openPr = useOpenPrLines(office);
  const [kind, setKind] = useState<ReceiptKind>(start?.kind ?? 'DIRECT');
  const [receivedOn, setReceivedOn] = useState(start?.received_on ?? todayInDhaka());
  const [lateReason, setLateReason] = useState(start?.late_reason ?? '');
  const [fromWhom, setFromWhom] = useState(start?.from_whom ?? '');
  const [voucher, setVoucher] = useState(start?.voucher_no ?? '');
  const [prRef, setPrRef] = useState(start?.pr_ref ?? '');
  const [poolReason, setPoolReason] = useState('');
  const [batch, setBatch] = useState(start?.source?.id ?? '');
  const [title, setTitle] = useState('');
  const [reference, setReference] = useState('');
  const [issue, setIssue] = useState(start?.issue?.id ?? '');
  const [lines, setLines] = useState<Line[]>(() => (start ? linesOf(start) : [newLine()]));
  const [files, setFiles] = useState<Record<string, File | undefined>>({});
  const [q, setQ] = useState('');
  const found = useReceivableItems(office, q);
  const [done, setDone] = useState<ReceiptDoc | null>(null);
  const inputs = useRef<Record<string, HTMLInputElement | null>>({});
  if (lookup.isLoading || !lookup.data) return <LoadingState />;
  const data = lookup.data;
  const fixedPool = SOURCED.includes(kind) || kind === 'RECOVERED';
  const grades = kind === 'RECOVERED' ? GRADES.slice(1) : GRADES;
  const papersNeeded = data.paper_kinds.includes(kind);
  const rateNeeded = data.rate_kinds.includes(kind);
  const approvers = data.approvers[kind].join('_') || 'nobody';
  const attached = Object.values(files).filter(Boolean) as File[];
  const patch = (key: string, p: Partial<Line>) =>
    setLines((all) => all.map((l) => (l.key === key ? { ...l, ...p } : l)));
  const choose = (k: ReceiptKind) => {
    setKind(k);
    const pool = SOURCED.includes(k) || k === 'RECOVERED' ? 'SAR' : 'IMP';
    setLines((all) =>
      all.map((l) => ({
        ...l,
        pool,
        grade: k === 'RECOVERED' && l.grade === 'NEW' ? 'SH' : l.grade,
      })),
    );
  };
  // Choosing a requisition fills the lines with what is still to come on it.
  const pickPr = (no: string) => {
    setPrRef(no);
    const found = openPr.data?.results.find((p) => p.no === no);
    if (!found) return;
    setLines(
      found.lines.map((l) => ({
        ...newLine(l.pool),
        item: {
          id: l.item,
          code: l.item_code,
          name_bn: l.item_name_bn,
          name_en: l.item_name_en,
          uom: l.uom,
          ft_in: l.ft_in,
        },
        qty: String(l.remaining),
        rate: l.est_rate === null ? '' : String(l.est_rate),
      })),
    );
  };
  const total = lines.reduce((sum, l) => sum + (value(l) ?? 0), 0);
  const problem = (): string => {
    if (lines.some((l) => !l.item)) return t('in.errors.item');
    if (lines.some((l) => !l.qty.trim())) return t('in.errors.qty');
    if (rateNeeded && lines.some((l) => !l.rate.trim())) return t('in.errors.rate');
    if (kind === 'AGAINST_PR' && !prRef.trim()) return t('in.errors.pr');
    if (SOURCED.includes(kind) && !batch && !title.trim()) return t('in.errors.source');
    if (kind === 'RECOVERED' && !issue) return t('in.errors.issue');
    if (isLate(receivedOn, data.late_reason_days) && !lateReason.trim()) return t('late.missing');
    if (papersNeeded && attached.length + (start?.attachments.length ?? 0) === 0)
      return t('in.errors.papers');
    return '';
  };
  const run = async () => {
    const wrong = problem();
    if (wrong) return void message.error(wrong);
    try {
      const sent = await send.mutateAsync({
        files: attached,
        ...(start ? { paper: start.id } : {}),
        input: {
          office,
          kind,
          header: {
            received_on: receivedOn,
            late_reason: lateReason,
            from_whom: fromWhom,
            voucher_no: voucher,
            ...(kind === 'AGAINST_PR' ? { pr_ref: prRef, pool_reason: poolReason } : {}),
            ...(kind === 'RECOVERED' ? { issue } : {}),
            ...(SOURCED.includes(kind)
              ? { source: batch ? { id: batch } : { title_bn: title, reference_no: reference } }
              : {}),
          },
          lines: lines.map((l) => ({
            item: l.item?.id ?? '',
            pool: l.pool,
            grade: l.grade,
            qty: l.qty,
            rate: l.rate,
          })),
        },
      });
      setDone(sent);
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  const reset = () => {
    setDone(null);
    if (start) return void navigate('/br/in/list');
    setLines([newLine()]);
    setFiles({});
    setReceivedOn(todayInDhaka());
    setLateReason('');
    setFromWhom('');
    setVoucher('');
    setPrRef('');
    setIssue('');
    setTitle('');
    setReference('');
    setBatch('');
  };
  const options = found.data ?? [];
  return (
    <div>
      <section className="br-out-card">
        <h2>
          <span className="br-out-n">{localizeDigits(1, i18n.language)}</span> {t('in.source')}
        </h2>
        <div className="br-out-radios" role="radiogroup" aria-label={t('in.source')}>
          {KINDS.map((k) => (
            <button
              key={k}
              type="button"
              role="radio"
              aria-checked={kind === k}
              disabled={Boolean(start) && kind !== k}
              className={`br-out-radio${kind === k ? ' on' : ''}`}
              onClick={() => choose(k)}
            >
              <b>{t(`in.kind.${k}`)}</b>
              <span>{t(`in.kindHint.${k}`)}</span>
            </button>
          ))}
        </div>
        <div className="br-out-grid">
          {kind === 'AGAINST_PR' && (
            <label className="br-out-field">
              <span>{t('in.header.prRef')}</span>
              <Select
                aria-label={t('in.header.prRef')}
                value={prRef || undefined}
                onChange={pickPr}
                options={openPr.data?.results.map((p) => ({
                  value: p.no,
                  label: `${p.no} · ${p.justification}`,
                }))}
              />
            </label>
          )}
          {kind === 'AGAINST_PR' && (
            <label className="br-out-field">
              <span>{t('in.header.poolReason')}</span>
              <Input
                aria-label={t('in.header.poolReason')}
                value={poolReason}
                onChange={(e) => setPoolReason(e.target.value)}
              />
            </label>
          )}
          {SOURCED.includes(kind) && (
            <>
              <label className="br-out-field">
                <span>{t('in.header.sourcePick')}</span>
                <Select
                  aria-label={t('in.header.sourcePick')}
                  allowClear
                  value={batch || undefined}
                  onChange={(v) => setBatch(v ?? '')}
                  options={withOwn(data.batches, start?.source).map((b) => ({
                    value: b.id,
                    label: b.title_bn,
                  }))}
                />
              </label>
              {!batch && (
                <>
                  <label className="br-out-field">
                    <span>{t('in.header.sourceTitle')}</span>
                    <Input value={title} onChange={(e) => setTitle(e.target.value)} />
                  </label>
                  <label className="br-out-field">
                    <span>{t('in.header.sourceRef')}</span>
                    <Input value={reference} onChange={(e) => setReference(e.target.value)} />
                  </label>
                </>
              )}
            </>
          )}
          {kind === 'RECOVERED' && (
            <label className="br-out-field grow">
              <span>{t('in.header.issue')}</span>
              <Select
                aria-label={t('in.header.issue')}
                value={issue || undefined}
                notFoundContent={t('in.header.issueNone')}
                onChange={setIssue}
                options={data.issues.map((i) => ({
                  value: i.id,
                  label: t('in.header.issueOpt', {
                    challan: i.challan_no,
                    who: bn ? i.receiver_name_bn : i.receiver_name_en,
                    received: localizeDigits(Number(i.received), i18n.language),
                    expected: localizeDigits(Number(i.expected ?? 0), i18n.language),
                  }),
                }))}
              />
            </label>
          )}
          <label className="br-out-field">
            <span>{t('in.header.voucher')}</span>
            <Input value={voucher} onChange={(e) => setVoucher(e.target.value)} />
          </label>
          <RealDate
            label={t('in.header.receivedOn')}
            value={receivedOn}
            reason={lateReason}
            lateDays={data.late_reason_days}
            onChange={({ day, reason }) => {
              if (day !== undefined) setReceivedOn(day);
              if (reason !== undefined) setLateReason(reason);
            }}
          />
          <label className="br-out-field">
            <span>{t('in.header.fromWhom')}</span>
            <Input value={fromWhom} onChange={(e) => setFromWhom(e.target.value)} />
          </label>
        </div>
      </section>

      <section className="br-out-card">
        <h2>
          <span className="br-out-n">{localizeDigits(2, i18n.language)}</span> {t('in.lines.title')}
        </h2>
        {lines.map((line, index) => (
          <div className="br-out-line" key={line.key} data-testid={`in-line-${index}`}>
            <label className="br-out-field grow">
              <span>{t('in.lines.item')}</span>
              <Select
                aria-label={t('in.lines.item')}
                showSearch
                filterOption={false}
                value={line.item?.id}
                placeholder={t('in.lines.search')}
                onSearch={setQ}
                onChange={(v) => patch(line.key, { item: options.find((o) => o.id === v) ?? null })}
                options={[
                  // after the matches: Enter takes the first one, which must not be the old choice
                  ...options,
                  ...(line.item && !options.some((o) => o.id === line.item?.id) ? [line.item] : []),
                ].map((i) => ({ value: i.id, label: `${i.code} · ${bn ? i.name_bn : i.name_en}` }))}
              />
            </label>
            <label className="br-out-field">
              <span>{t('in.lines.pool')}</span>
              <Select
                aria-label={t('in.lines.pool')}
                value={line.pool}
                disabled={fixedPool}
                onChange={(v) => patch(line.key, { pool: v })}
                options={POOLS.map((p) => ({ value: p, label: t(`pool.${p}`) }))}
              />
            </label>
            <label className="br-out-field">
              <span>{t('in.lines.grade')}</span>
              <Select
                aria-label={t('in.lines.grade')}
                value={line.grade}
                onChange={(v) => patch(line.key, { grade: v })}
                options={grades.map((g) => ({ value: g, label: t(`out.grade.${g}`) }))}
              />
            </label>
            <label className="br-out-field">
              <span>
                {t('in.lines.qty')} <b className="br-out-req">*</b>
              </span>
              <Input
                aria-label={t('in.lines.qty')}
                placeholder={line.item?.ft_in ? t('in.lines.ftIn') : ''}
                value={line.qty}
                onChange={(e) => patch(line.key, { qty: e.target.value })}
                addonAfter={line.item && <Unit code={line.item.uom} />}
              />
            </label>
            <label className="br-out-field">
              <span>
                {t('in.lines.rate')} {rateNeeded && <b className="br-out-req">*</b>}
              </span>
              <Input
                aria-label={t('in.lines.rate')}
                inputMode="decimal"
                value={line.rate}
                onChange={(e) => patch(line.key, { rate: e.target.value })}
              />
            </label>
            <div className="br-out-field">
              <span>{t('in.lines.value')}</span>
              <div className="br-out-avail" data-testid={`in-value-${index}`}>
                {value(line) === null ? '—' : formatNumber(value(line) ?? 0, i18n.language, 2)}
              </div>
            </div>
            <Button
              type="text"
              danger
              aria-label={t('in.lines.remove')}
              disabled={lines.length === 1}
              onClick={() => setLines((all) => all.filter((l) => l.key !== line.key))}
            >
              {CLOSE}
            </Button>
          </div>
        ))}
        <div className="br-out-actions">
          <Button onClick={() => setLines((all) => [...all, newLine(all[0]?.pool, all[0]?.grade)])}>
            {t('in.lines.add')}
          </Button>
          <b data-testid="in-total">
            {`${t('in.lines.total')}: ${TAKA} ${formatNumber(total, i18n.language, 2)}`}
          </b>
        </div>
        <p className="br-out-hint">{t('in.lines.hint')}</p>
      </section>

      <section className="br-out-card">
        <h2>
          <span className="br-out-n">{localizeDigits(3, i18n.language)}</span>{' '}
          {t('in.papers.title')}
        </h2>
        <div className="br-out-grid">
          {PAPER_SLOTS.map((slot) => (
            <div className="br-out-field" key={slot}>
              <span>{t(`in.papers.${slot}`)}</span>
              <input
                ref={(el) => {
                  inputs.current[slot] = el;
                }}
                type="file"
                hidden
                aria-label={t(`in.papers.${slot}`)}
                onChange={(e) => setFiles((f) => ({ ...f, [slot]: e.target.files?.[0] }))}
              />
              <Button onClick={() => inputs.current[slot]?.click()}>
                {files[slot]?.name ?? t('in.papers.add')}
              </Button>
            </div>
          ))}
        </div>
        {papersNeeded && <p className="br-out-hint">{t('in.papers.required')}</p>}
        <div className="br-out-actions">
          <span className="br-out-hint">{t(`in.review.${approvers}`)}</span>
          <Button type="primary" size="large" loading={send.isPending} onClick={() => void run()}>
            {send.isPending ? t('in.review.sending') : t('in.review.submit')}
          </Button>
        </div>
      </section>

      {done && (
        <Modal
          open
          footer={null}
          closable={false}
          title={done.stage === 'POSTED' ? t('in.done.title') : t('in.done.sentTitle')}
        >
          {done.number && (
            <p>
              {t('in.done.number')}{' '}
              <b data-testid="receipt-no">{localizeDigits(done.number, i18n.language)}</b>
            </p>
          )}
          {done.stage === 'WAITING_INCHARGE' && <p>{t('in.done.waiting')}</p>}
          <div className="br-out-actions">
            <Button type="primary" onClick={reset}>
              {t('in.done.done')}
            </Button>
          </div>
        </Modal>
      )}
    </div>
  );
}
