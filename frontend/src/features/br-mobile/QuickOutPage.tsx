import { App as AntApp } from 'antd';
import { lazy, Suspense, useDeferredValue, useState } from 'react';
import { useNavigate } from 'react-router';
import {
  useAskOtp,
  useCancelOut,
  useConfirmOut,
  useLookup,
  useSendDirectOut,
  useStock,
  useStores,
} from '@/api/brDirectOut';
import type { Codes, DirectOutDoc, OtpAsk, StockItem } from '@/api/brDirectOut';
import { useLimitCheck } from '@/api/brLimits';
import { errorText } from '@/api/errors';
import { DoneModal } from '@/features/br-store/direct-out/DoneModal';
import { OpenIssues } from '@/features/br-store/direct-out/OpenIssues';
import { OtpModal } from '@/features/br-store/direct-out/OtpModal';
import { emptyForm, newLine, toInput } from '@/features/br-store/direct-out/state';
import type { LineState } from '@/features/br-store/direct-out/state';
import { LimitText } from '@/features/br-store/LimitText';
import { registerBrStoreStrings } from '@/features/br-store/i18n';
import { BR_ITEMS_NS } from '@/features/br-items/i18n';
import { PoolChip } from '@/features/br-items/PoolChip';
import '@/features/br-store/br-store.css';
import { MIcon } from './MIcon';
import { Choices, Head, ListState, Note, Pic, Stepper } from './parts';
import { useWords } from './words';

registerBrStoreStrings();
const CameraScanner = lazy(() => import('@/components/scan/CameraScanner'));

type Row = LineState & { of: StockItem };
type Done = { id: string; challan: string; waiting: 'tier' | null; split: boolean };

/** Quick stock out: who and for what, then the items, then the code. The same service as the desktop page. */
export default function QuickOutPage() {
  const { t, pick } = useWords();
  const stores = useStores();
  const [chosen, setChosen] = useState('');
  const office = chosen || stores.data?.[0]?.key;
  if (!office)
    return (
      <>
        <Head title={t('out.title')} back="/m" />
        <div className="br-m-body">
          <ListState query={stores} empty text={t('out.noStore')} />
        </div>
      </>
    );
  return (
    <Form
      key={office}
      office={office}
      store={
        (stores.data?.length ?? 0) > 1 ? (
          <select
            className="br-m-field"
            aria-label={t('out.store')}
            value={office}
            onChange={(e) => setChosen(e.target.value)}
          >
            {stores.data?.map((s) => (
              <option key={s.key} value={s.key}>
                {pick(s.name_bn, s.name_en)}
              </option>
            ))}
          </select>
        ) : null
      }
    />
  );
}

function Form({ office, store }: { office: string; store: React.ReactNode }) {
  const { t, pick, digits, qty, qtyUnit } = useWords();
  const { message } = AntApp.useApp();
  const navigate = useNavigate();
  const lookup = useLookup(office);
  const send = useSendDirectOut();
  const askOtp = useAskOtp();
  const confirm = useConfirmOut();
  const cancel = useCancelOut();
  const [step, setStep] = useState(1);
  const [gang, setGang] = useState('');
  const [person, setPerson] = useState('');
  const [work, setWork] = useState('');
  const [note, setNote] = useState('');
  const [rows, setRows] = useState<Row[]>([]);
  const [q, setQ] = useState('');
  const [camera, setCamera] = useState(false);
  const found = useStock(office, useDeferredValue(q));
  const [doc, setDoc] = useState<DirectOutDoc | null>(null);
  const [sentAs, setSentAs] = useState(''); // what `doc` was made from
  const [ask, setAsk] = useState<OtpAsk | null>(null);
  const [error, setError] = useState('');
  const [done, setDone] = useState<Done | null>(null);
  const limitOf = useLimitCheck(office, person || undefined, rows);
  const data = lookup.data;
  const people = gang
    ? (data?.gangs.find((g) => g.id === gang)?.members ?? [])
    : (data?.employees ?? []);
  const type = data?.work_types.find((w) => w.id === work);

  if (step === 1)
    return (
      <>
        <Head title={t('out.title')} sub={t('out.step1')} back="/m" />
        <div className="br-m-body">
          {store}
          <OpenIssues
            office={office}
            editing=""
            typed={false}
            onCorrect={(id) => {
              // the full form holds every field of the paper
              const query = new URLSearchParams({ office, paper: id });
              void navigate(`/br/out?${query.toString()}`);
            }}
            onPosted={(x) => setDone({ id: x.id, challan: x.challan, waiting: null, split: false })}
          />
          {done && <DoneModal {...done} onDone={() => void navigate('/m')} />}
          <ListState query={lookup} empty={false} text="" />
          {data && (
            <>
              <h2>{t('out.gang')}</h2>
              <select
                className="br-m-field"
                aria-label={t('out.gang')}
                value={gang}
                onChange={(e) => {
                  setGang(e.target.value);
                  setPerson('');
                }}
              >
                <option value="">{t('out.anyone')}</option>
                {data.gangs.map((g) => (
                  <option key={g.id} value={g.id}>
                    {t('gang', { n: digits(g.number) })} · {pick(g.section_bn, g.section_en)}
                  </option>
                ))}
              </select>
              <h2>{t('out.person')}</h2>
              <select
                className="br-m-field"
                aria-label={t('out.person')}
                value={person}
                onChange={(e) => setPerson(e.target.value)}
              >
                <option value="">{t('out.personPick')}</option>
                {people.map((p) => (
                  <option key={p.id} value={p.id}>
                    {pick(p.name_bn, p.name_en)} ({pick(p.designation_bn, p.designation_en)})
                  </option>
                ))}
              </select>
              <h2>{t('new.workType')}</h2>
              <Choices
                label={t('new.workType')}
                options={data.work_types.map((w) => ({
                  value: w.id,
                  label: pick(w.name_bn, w.name_en),
                }))}
                value={[work]}
                onChange={setWork}
              />
              <h2>{t('new.note')}</h2>
              <input
                className="br-m-field"
                aria-label={t('new.note')}
                maxLength={300}
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
              <button
                type="button"
                className="br-m-btn"
                disabled={!person || !work}
                onClick={() => setStep(2)}
              >
                {t('next')} <MIcon name="chev" size={18} />
              </button>
            </>
          )}
        </div>
      </>
    );

  const add = (item: StockItem) => {
    const place = item.stock[0];
    if (!place) return;
    setRows((all) => [
      ...all,
      {
        ...newLine(),
        item: item.id,
        pool: place.pool,
        grade: place.grade,
        qty: item.ft_in ? '' : '1',
        of: item,
      },
    ]);
    setQ('');
  };
  const edit = (key: string, part: Partial<Row>) =>
    setRows((all) => all.map((r) => (r.key === key ? { ...r, ...part } : r)));
  const rule = data?.approval;
  const over = rule === 'above_limit' && rows.some((r) => limitOf(r)?.over);
  const ready =
    rows.length > 0 && rows.every((r) => (r.of.ft_in ? r.qty.trim() !== '' : Number(r.qty) > 0));
  const finish = (d: DirectOutDoc, waiting: Done['waiting']) =>
    setDone({ id: d.id, challan: d.challan_no, waiting, split: d.children.length > 0 });
  const run = async () => {
    try {
      const input = toInput({
        ...emptyForm(office),
        kind: gang ? 'GANG_MEMBER' : 'EMPLOYEE',
        gang,
        person,
        via: 'IN_PERSON',
        workType: work,
        description: note.trim() || (type?.name_bn ?? ''),
        lines: rows,
      });
      // The stock of an issue is held as soon as it is written. When the code could not be sent, the next press goes
      // on with the same issue; a changed one gives the held stock back first.
      const text = JSON.stringify(input);
      let sent = doc;
      if (sent && sentAs !== text) {
        await cancel.mutateAsync(sent.id);
        setDoc(null);
        sent = null;
      }
      if (!sent) {
        sent = await send.mutateAsync({ input });
        setDoc(sent);
        setSentAs(text);
      }
      if (sent.stage === 'WAITING_TIER') return finish(sent, 'tier');
      const asked = await askOtp.mutateAsync(sent.id);
      if (asked.otp_required) return setAsk(asked);
      finish(await confirm.mutateAsync({ id: sent.id, codes: {} }), null);
    } catch (e) {
      void message.error(errorText(e));
    }
  };
  /** Back to who and for what: the held stock is given back, or it would show up there as a second open issue. */
  const leave = () => {
    if (doc) cancel.mutate(doc.id);
    setDoc(null);
    setStep(1);
  };
  const submitCodes = async (codes: Codes) => {
    if (!doc) return;
    setError('');
    try {
      const posted = await confirm.mutateAsync({ id: doc.id, codes });
      setAsk(null);
      finish(posted, null);
    } catch (e) {
      setError(errorText(e));
    }
  };
  const options = q.trim() ? (found.data ?? []).filter((i) => i.stock.length > 0) : [];
  return (
    <>
      <Head title={t('out.title')} sub={t('out.step2')} back={leave} />
      <div className="br-m-body">
        <div className="br-m-input">
          <MIcon name="search" size={18} />
          <input
            type="search"
            aria-label={t('searchItems')}
            placeholder={t('searchItems')}
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <button type="button" aria-label={t('scan')} onClick={() => setCamera(true)}>
            <MIcon name="scan" size={20} />
          </button>
        </div>
        {q.trim() !== '' && (
          <>
            <ListState query={found} empty={options.length === 0} text={t('noItems')} />
            <ul className="br-m-list" aria-label={t('out.found')}>
              {options.slice(0, 8).map((i) => (
                <li key={i.id}>
                  <button type="button" className="br-m-item" onClick={() => add(i)}>
                    <Pic icon="box" tone="blue" />
                    <span className="grow">
                      <b>{pick(i.name_bn, i.name_en)}</b>
                      <small>{i.code}</small>
                    </span>
                    <MIcon name="plus" />
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
        <ul className="br-m-list" aria-label={t('out.chosen')}>
          {rows.map((r) => {
            const place = r.of.stock.find((s) => s.pool === r.pool && s.grade === r.grade);
            const name = pick(r.of.name_bn, r.of.name_en);
            return (
              <li key={r.key} className="br-m-item wrap">
                <div className="grow">
                  <b>{name}</b>
                  <small>
                    <PoolChip code={r.pool} /> {t(`grade.${r.grade}`)} ·{' '}
                    {t('out.free', { n: qtyUnit(place?.available, r.of.uom) })}
                  </small>
                  <LimitText check={limitOf(r)} />
                </div>
                <Stepper
                  label={name}
                  value={r.qty}
                  typed={r.of.ft_in}
                  onChange={(v) => edit(r.key, { qty: v })}
                  onRemove={() => setRows((all) => all.filter((x) => x.key !== r.key))}
                />
                {r.of.stock.length > 1 && (
                  <select
                    className="br-m-field"
                    aria-label={t('out.place', { what: name })}
                    value={`${r.pool}|${r.grade}`}
                    onChange={(e) => {
                      const [pool = '', grade = ''] = e.target.value.split('|');
                      edit(r.key, { pool, grade });
                    }}
                  >
                    {r.of.stock.map((s) => (
                      <option key={`${s.pool}|${s.grade}`} value={`${s.pool}|${s.grade}`}>
                        {t(`${BR_ITEMS_NS}:cleanup.pool.${s.pool}`, { defaultValue: s.pool })} ·{' '}
                        {t(`grade.${s.grade}`)} · {qty(s.available)}
                      </option>
                    ))}
                  </select>
                )}
                {r.of.ft_in && (
                  <button
                    type="button"
                    className="br-m-btn red small"
                    onClick={() => setRows((all) => all.filter((x) => x.key !== r.key))}
                  >
                    {t('out.remove')}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
        {rows.length === 0 && q.trim() === '' && <p className="br-m-state">{t('out.pickItems')}</p>}
        {over && <Note>{t('out.over')}</Note>}
        {rule === 'always' && <Note>{t('out.always')}</Note>}
        <button
          type="button"
          className="br-m-btn"
          disabled={
            !ready || send.isPending || askOtp.isPending || confirm.isPending || cancel.isPending
          }
          onClick={() => void run()}
        >
          <MIcon name="out" size={18} /> {t(data?.otp_required ? 'out.sendCode' : 'out.issue')}
        </button>
      </div>
      {camera && (
        <Suspense fallback={null}>
          <CameraScanner
            onScan={(code) => {
              setQ(code.trim());
              setCamera(false);
            }}
            onClose={() => setCamera(false)}
          />
        </Suspense>
      )}
      {ask && (
        <OtpModal
          ask={ask}
          error={error}
          busy={confirm.isPending}
          onConfirm={(c) => void submitCodes(c)}
          onLater={() => {
            // the paper waits in the list of the first step
            setAsk(null);
            setDoc(null);
            setRows([]);
            setStep(1);
          }}
          onCancel={() => {
            if (doc) cancel.mutate(doc.id);
            setAsk(null);
            setDoc(null);
          }}
        />
      )}
      {done && <DoneModal {...done} onDone={() => void navigate('/m')} />}
    </>
  );
}
