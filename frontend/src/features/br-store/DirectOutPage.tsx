import { App as AntApp, Select } from 'antd';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  useAskOtp,
  deleteFormDraft,
  fetchFormDraft,
  putFormDraft,
  useCancelOut,
  useConfirmOut,
  useLookup,
  useSendDirectOut,
  useStores,
} from '@/api/brDirectOut';
import type { Codes, DirectOutDoc, OtpAsk, StockItem } from '@/api/brDirectOut';
import { errorText } from '@/api/errors';
import { LoadingState } from '@/components/states';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import { DoneModal } from './direct-out/DoneModal';
import { LimitBanner } from './direct-out/LimitBanner';
import { LineEditor } from './direct-out/LineEditor';
import { OpenIssues } from './direct-out/OpenIssues';
import { OtpModal } from './direct-out/OtpModal';
import { ReceiverSection } from './direct-out/ReceiverSection';
import { ReviewSection } from './direct-out/ReviewSection';
import { WorkSection } from './direct-out/WorkSection';
import {
  clearDraft,
  emptyForm,
  itemsReady,
  costUnknown,
  lineStatus,
  loadDraft,
  receiverReady,
  saveDraft,
  toInput,
  workReady,
} from './direct-out/state';
import type { FormState, Saved } from './direct-out/state';
import './br-store.css';

registerBrStoreStrings();

/** Direct stock out (docs/mockup/theme.html#out): four steps on one page, a code before the stock moves. */
export default function DirectOutPage() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const stores = useStores();
  const [picked, setPicked] = useState<string | undefined>();
  const office = picked ?? stores.data?.[0]?.key;
  if (stores.isLoading) return <LoadingState />;
  if (!office) return <p className="br-cleanup-empty">{t('out.noStore')}</p>;
  const bn = i18n.language === 'bn';
  return (
    <div className="br-page br-out">
      <h1>{t('out.title')}</h1>
      <p>{t('out.subtitle')}</p>
      {(stores.data?.length ?? 0) > 1 && (
        <label className="br-out-field" style={{ maxWidth: 360 }}>
          <span>{t('out.store')}</span>
          <Select
            aria-label={t('out.store')}
            value={office}
            onChange={setPicked}
            options={stores.data?.map((s) => ({ value: s.key, label: bn ? s.name_bn : s.name_en }))}
          />
        </label>
      )}
      <Wizard key={office} office={office} />
    </div>
  );
}

type Waiting = 'incharge' | 'tier' | null;

function Wizard({ office }: { office: string }) {
  const { t } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const lookup = useLookup(office);
  const send = useSendDirectOut();
  const askOtp = useAskOtp();
  const confirm = useConfirmOut();
  const cancel = useCancelOut();
  const [saved, setSaved] = useState<Saved>(
    () => loadDraft(office) ?? { form: emptyForm(office), items: {} },
  );
  const { form, items } = saved;
  const setForm = (next: (f: FormState) => FormState) =>
    setSaved((s) => ({ ...s, form: next(s.form) }));
  const setItems = (next: (i: Record<string, StockItem>) => Record<string, StockItem>) =>
    setSaved((s) => ({ ...s, items: next(s.items) }));
  const [doc, setDoc] = useState<DirectOutDoc | null>(null);
  const [ask, setAsk] = useState<OtpAsk | null>(null);
  const [otpError, setOtpError] = useState('');
  const [done, setDone] = useState<{
    id: string;
    challan: string;
    waiting: Waiting;
    split: boolean;
    keep?: boolean; // an older issue was handed over: the form keeps what is typed
  } | null>(null);

  useEffect(() => saveDraft(saved), [saved]);

  // The same draft on the server, so another device can carry on (D-BR-059). The browser copy stays the fast path:
  // the server one is read once, and only used when this browser has nothing typed yet.
  const serverKey = `direct-out:${office}`;
  const untouched = useRef(!loadDraft(office));
  const lastSave = useRef<Promise<unknown>>(Promise.resolve());
  const pending = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => {
    if (!untouched.current) return;
    void fetchFormDraft(serverKey)
      .then((r) => {
        const s = r.data as Partial<Saved> | null;
        if (s?.form && untouched.current)
          setSaved({ form: { ...emptyForm(office), ...s.form }, items: s.items ?? {} });
      })
      .catch(() => undefined);
  }, [serverKey, office]);
  useEffect(() => {
    if (saved.form.lines.every((l) => !l.item) && !saved.form.person) return;
    untouched.current = false;
    const timer = setTimeout(
      () => (lastSave.current = putFormDraft(serverKey, saved).catch(() => undefined)),
      1500,
    );
    pending.current = timer;
    return () => clearTimeout(timer);
  }, [saved, serverKey]);

  if (lookup.isLoading || !lookup.data) return <LoadingState />;
  const data = lookup.data;
  const change = (patch: Partial<FormState>) => setForm((f) => ({ ...f, ...patch }));
  const fail = (error: unknown) => void message.error(errorText(error));
  const picked = form.lines.filter((l) => l.item);
  const over = picked
    .filter((l) => lineStatus(l, items[l.item]) === 'over')
    .map((l) => {
      const item = items[l.item];
      const limit = item?.limits.find((x) => x.pool === l.pool);
      return {
        name: item?.name_en ?? '',
        limit: limit?.per_issue_qty ?? limit?.per_month_qty ?? '',
        qty: l.qty,
        costUnknown: costUnknown(l, item),
      };
    });
  const ok = [receiverReady(form), itemsReady(form), workReady(form)];
  const ready = ok.every(Boolean);
  const current = ok.findIndex((x) => !x);
  // a save not yet made is dropped, and one on its way is waited for: it would bring an issue back that was sent already
  const forget = () => {
    clearTimeout(pending.current);
    clearDraft(office);
    void lastSave.current.then(() => deleteFormDraft(serverKey)).catch(() => undefined);
  };
  const finish = (d: DirectOutDoc, waiting: Waiting) => {
    forget();
    setDone({ id: d.id, challan: d.challan_no, waiting, split: d.children.length > 0 });
  };
  const run = async () => {
    try {
      const sent = await send.mutateAsync(toInput(form));
      setDoc(sent);
      if (sent.stage === 'WAITING_INCHARGE') return finish(sent, 'incharge');
      if (sent.stage === 'WAITING_TIER') return finish(sent, 'tier');
      const asked = await askOtp.mutateAsync(sent.id);
      if (!asked.otp_required)
        return finish(await confirm.mutateAsync({ id: sent.id, codes: {} }), null);
      setAsk(asked);
    } catch (error) {
      fail(error);
    }
  };
  const submitCodes = async (codes: Codes) => {
    if (!doc) return;
    setOtpError('');
    try {
      const posted = await confirm.mutateAsync({ id: doc.id, codes });
      setAsk(null);
      finish(posted, null);
    } catch (error) {
      setOtpError(errorText(error));
    }
  };
  const abandon = () => {
    if (doc) cancel.mutate(doc.id);
    setAsk(null);
    setDoc(null);
  };
  const reset = () => {
    forget();
    setSaved({ form: emptyForm(office), items: {} });
  };
  const steps = ['receiver', 'items', 'work', 'review'] as const;
  return (
    <>
      <OpenIssues
        office={office}
        onPosted={(d) =>
          setDone({ id: d.id, challan: d.challan, waiting: null, split: false, keep: true })
        }
      />
      <ol className="br-steps" aria-label={t('out.steps')}>
        {steps.map((s, i) => (
          <li
            key={s}
            className={`br-step${i < (current < 0 ? 3 : current) ? ' done' : ''}${i === (current < 0 ? 3 : current) ? ' cur' : ''}`}
          >
            <span className="n">{i + 1}</span>
            <span>{t(`out.step.${s}`)}</span>
          </li>
        ))}
      </ol>
      <Card n={1} title={t('out.receiver.title')}>
        <ReceiverSection form={form} lookup={data} onChange={change} />
      </Card>
      <Card n={2} title={t('out.items.title')}>
        <LineEditor
          office={office}
          lines={form.lines}
          items={items}
          onItems={(found) =>
            setItems((prev) => ({ ...prev, ...Object.fromEntries(found.map((i) => [i.id, i])) }))
          }
          onChange={(lines) => change({ lines })}
        />
        <LimitBanner over={over} />
      </Card>
      <Card n={3} title={t('out.work.title')}>
        <WorkSection form={form} lookup={data} onChange={change} />
      </Card>
      <Card n={4} title={t('out.review.title')}>
        <ReviewSection
          form={form}
          items={items}
          needsIncharge={data.needs_incharge}
          otpRequired={data.otp_required}
          ready={ready}
          busy={send.isPending || askOtp.isPending}
          onSend={() => void run()}
          onClear={reset}
        />
      </Card>
      {ask && (
        <OtpModal
          ask={ask}
          error={otpError}
          busy={confirm.isPending}
          onConfirm={(c) => void submitCodes(c)}
          onCancel={abandon}
        />
      )}
      {done && (
        <DoneModal
          {...done}
          onDone={() => {
            setDone(null);
            if (done.keep) return;
            setDoc(null);
            reset();
          }}
        />
      )}
    </>
  );
}

function Card({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <section className="br-out-card" aria-label={title}>
      <h2>
        <span className="br-out-n">{n}</span> {title}
      </h2>
      {children}
    </section>
  );
}
