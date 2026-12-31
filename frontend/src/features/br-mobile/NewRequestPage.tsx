import { App as AntApp } from 'antd';
import { useState } from 'react';
import { useNavigate, useParams } from 'react-router';
import { useMobileForm, useMobileReq, useSendRequest } from '@/api/brMobile';
import type { MobileItem, MobileReqDoc } from '@/api/brMobile';
import { useLimitCheck } from '@/api/brLimits';
import { errorText } from '@/api/errors';
import { formatKm, parseKm } from '@/features/br-org/kmNotation';
import { LimitText } from '@/features/br-store/LimitText';
import { formatFtIn } from '@/i18n/lengths';
import { ItemPicker } from './ItemPicker';
import { MIcon } from './MIcon';
import { Choices, Head, ListState, Note, Stepper } from './parts';
import { useWords } from './words';

interface Chosen {
  item: Pick<MobileItem, 'id' | 'name_bn' | 'name_en' | 'ft_in'>;
  qty: string;
}

/** Screens 3 and 4, for a new request or (`/m/requests/:id/edit`) one that the store sent back. */
export default function NewRequestPage() {
  const { id } = useParams();
  return id ? <Change id={id} /> : <Editor />;
}

function Change({ id }: { id: string }) {
  const { t } = useWords();
  const req = useMobileReq(id);
  if (req.data) return <Editor key={id} from={req.data} />;
  return (
    <>
      <Head title={t('new.changeTitle')} back={`/m/requests/${id}`} />
      <div className="br-m-body">
        <ListState query={req} empty={false} text="" />
      </div>
    </>
  );
}

const linesOf = (d: MobileReqDoc | undefined): Record<string, Chosen> =>
  Object.fromEntries(
    (d?.lines ?? []).map((l) => [
      l.item,
      {
        item: { id: l.item, name_bn: l.item_name_bn, name_en: l.item_name_en, ft_in: l.ft_in },
        qty: l.ft_in ? formatFtIn(String(l.asked)) : String(Number(l.asked)),
      },
    ]),
  );

function Editor({ from }: { from?: MobileReqDoc }) {
  const { t, pick, digits } = useWords();
  const navigate = useNavigate();
  const { message } = AntApp.useApp();
  const [chosen, setChosen] = useState<Record<string, Chosen>>(() => linesOf(from));
  const [step, setStep] = useState(1);
  const form = useMobileForm();
  const send = useSendRequest();
  const [workType, setWorkType] = useState(from?.work.work_type ?? '');
  const [sides, setSides] = useState<string[]>(from?.work.line_side ?? []);
  const [kmFrom, setKmFrom] = useState(formatKm(from?.work.km_from));
  const [kmTo, setKmTo] = useState(formatKm(from?.work.km_to));
  const [note, setNote] = useState(from?.work.description ?? '');
  const [collector, setCollector] = useState(from?.collector?.id ?? '');

  const lines = Object.values(chosen);
  const limitOf = useLimitCheck(
    form.data?.office,
    'me',
    lines.map((l) => ({ item: l.item.id, qty: l.qty })),
    from?.id,
  );
  const set = (item: Chosen['item'], qty: string) =>
    setChosen((c) => ({ ...c, [item.id]: { item, qty } }));
  const drop = (id: string) =>
    setChosen((c) => Object.fromEntries(Object.entries(c).filter(([key]) => key !== id)));
  const filled = (l: Chosen) => (l.item.ft_in ? l.qty.trim() !== '' : Number(l.qty) > 0);
  const complete = lines.length > 0 && lines.every(filled);

  if (step === 1)
    return (
      <>
        <Head
          title={t(from ? 'new.changeTitle' : 'new.title')}
          sub={t('new.step1')}
          back={from ? `/m/requests/${from.id}` : '/m'}
        />
        <div className="br-m-body with-cart">
          {from && (
            <ul className="br-m-list" aria-label={t('new.inIt')}>
              {lines.map((l) => (
                <li key={l.item.id} className="br-m-item">
                  <b className="grow">{pick(l.item.name_bn, l.item.name_en)}</b>
                  <button
                    type="button"
                    className="br-m-btn red small"
                    aria-label={t('new.takeOut', { what: pick(l.item.name_bn, l.item.name_en) })}
                    onClick={() => drop(l.item.id)}
                  >
                    {t('out.remove')}
                  </button>
                  <Stepper
                    label={pick(l.item.name_bn, l.item.name_en)}
                    value={l.qty}
                    typed={l.item.ft_in}
                    onChange={(v) => set(l.item, v)}
                    onRemove={() => drop(l.item.id)}
                  />
                </li>
              ))}
            </ul>
          )}
          <ItemPicker
            note={(i) => (chosen[i.id] ? <LimitText check={limitOf({ item: i.id })} /> : null)}
            action={(i) => {
              const have = chosen[i.id];
              if (!have)
                return (
                  <button
                    type="button"
                    className="br-m-btn out small"
                    aria-label={t('new.addItem', { what: pick(i.name_bn, i.name_en) })}
                    onClick={() => set(i, i.ft_in ? '' : '1')}
                  >
                    <MIcon name="plus" size={15} /> {t('new.add')}
                  </button>
                );
              return (
                <Stepper
                  label={pick(i.name_bn, i.name_en)}
                  value={have.qty}
                  typed={i.ft_in}
                  onChange={(v) => set(i, v)}
                  onRemove={() => drop(i.id)}
                />
              );
            }}
          />
        </div>
        {lines.length > 0 && (
          <button
            type="button"
            className="br-m-cart"
            disabled={!complete}
            onClick={() => setStep(2)}
          >
            <MIcon name="req" />
            <span className="grow">
              <b>{t('new.chosen', { n: digits(lines.length) })}</b>
              <small>
                {lines
                  .map((l) => `${pick(l.item.name_bn, l.item.name_en)} ${digits(l.qty)}`)
                  .join(' · ')}
              </small>
            </span>
            <b>{t('next')} ›</b>
          </button>
        )}
      </>
    );

  const f = form.data;
  const type = f?.work_types.find((w) => w.id === workType);
  const collectors = f?.collectors ?? [];
  const who =
    collector || (collectors.some((c) => c.id === f?.me && c.reachable) ? f?.me : '') || '';
  const submit = async () => {
    if (!f || !type) return;
    try {
      const said = {
        collector: who,
        work: {
          work_type: type.id,
          line_side: sides,
          km_from: String(parseKm(kmFrom)),
          km_to: String(parseKm(kmTo)),
          description: note.trim() || type.name_bn, // the paper needs a word on the work; typing is optional
        },
        lines: lines.map((l) => ({ item: l.item.id, qty: l.qty })),
      };
      const made = await send.mutateAsync(
        from
          ? { id: from.id, body: said }
          : { body: { office: f.office, via: 'APP', gang: f.gang, requester: f.me, ...said } },
      );
      // a repeat of an earlier press gives back that request as it is now: it may have moved on meanwhile
      if (made.state === 'DRAFT') void message.warning(t('new.sentBackMeanwhile'));
      else if (made.state === 'CANCELLED') void message.warning(t('new.cancelledMeanwhile'));
      else void message.success(t('new.sent'));
      void navigate(`/m/requests/${made.id}`, { replace: true });
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <>
      <Head title={t('new.workTitle')} sub={t('new.step2')} back={() => setStep(1)} />
      <div className="br-m-body">
        <ListState query={form} empty={false} text="" />
        {f && (
          <>
            <h2>{t('new.workType')}</h2>
            <Choices
              label={t('new.workType')}
              options={f.work_types.map((w) => ({
                value: w.id,
                label: pick(w.name_bn, w.name_en),
              }))}
              value={[workType]}
              onChange={setWorkType}
            />
            <h2>{t('new.line')}</h2>
            <Choices
              label={t('new.line')}
              options={f.line_sides.map((s) => ({ value: s, label: t(`side.${s}`) }))}
              value={sides}
              onChange={(s) =>
                setSides((now) => (now.includes(s) ? now.filter((x) => x !== s) : [...now, s]))
              }
            />
            <h2>{t('new.km')}</h2>
            <div className="br-m-pair">
              <input
                className="br-m-field"
                aria-label={t('new.kmFrom')}
                placeholder={digits('299/4')}
                value={kmFrom}
                onChange={(e) => setKmFrom(e.target.value)}
              />
              <input
                className="br-m-field"
                aria-label={t('new.kmTo')}
                placeholder={digits('299/6')}
                value={kmTo}
                onChange={(e) => setKmTo(e.target.value)}
              />
            </div>
            <h2>{t('new.collector')}</h2>
            <select
              className="br-m-field"
              aria-label={t('new.collector')}
              value={who}
              onChange={(e) => setCollector(e.target.value)}
            >
              <option value="">{t('new.collectorPick')}</option>
              {collectors.map((c) => (
                <option key={c.id} value={c.id} disabled={!c.reachable}>
                  {pick(c.name_bn, c.name_en)} ({pick(c.designation_bn, c.designation_en)})
                  {c.reachable ? '' : ` — ${t('new.noNumber')}`}
                </option>
              ))}
            </select>
            <h2>{t('new.note')}</h2>
            <textarea
              className="br-m-field"
              aria-label={t('new.note')}
              rows={2}
              maxLength={300}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
            {lines.some((l) => limitOf({ item: l.item.id })?.over) && (
              <Note>{t('new.overLimit')}</Note>
            )}
            {!type && <Note>{t('new.pickWork')}</Note>}
            <button
              type="button"
              className="br-m-btn"
              disabled={!type || send.isPending}
              onClick={() => void submit()}
            >
              <MIcon name="send" size={18} /> {send.isPending ? t('new.sending') : t('new.send')}
            </button>
          </>
        )}
      </div>
    </>
  );
}
