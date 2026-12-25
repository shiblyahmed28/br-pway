import { App as AntApp } from 'antd';
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { useMobileForm, useSendRequest } from '@/api/brMobile';
import type { MobileItem } from '@/api/brMobile';
import { errorText } from '@/api/errors';
import { parseKm } from '@/features/br-org/kmNotation';
import { ItemPicker } from './ItemPicker';
import { MIcon } from './MIcon';
import { Choices, Head, ListState, Note, Stepper } from './parts';
import { useWords } from './words';

interface Chosen {
  item: MobileItem;
  qty: string;
}

const digitsOnly = (text: string) => text.replace(/[০-৯]/g, (d) => String('০১২৩৪৫৬৭৮৯'.indexOf(d)));

/** Screens 3 and 4: pick the items, then say for what work and who collects. */
export default function NewRequestPage() {
  const { t, pick, digits } = useWords();
  const navigate = useNavigate();
  const { message } = AntApp.useApp();
  const [chosen, setChosen] = useState<Record<string, Chosen>>({});
  const [step, setStep] = useState(1);
  const form = useMobileForm();
  const send = useSendRequest();
  const [workType, setWorkType] = useState('');
  const [sides, setSides] = useState<string[]>([]);
  const [kmFrom, setKmFrom] = useState('');
  const [kmTo, setKmTo] = useState('');
  const [note, setNote] = useState('');
  const [collector, setCollector] = useState('');

  const lines = Object.values(chosen);
  const set = (item: MobileItem, qty: string) =>
    setChosen((c) => ({ ...c, [item.id]: { item, qty } }));
  const drop = (id: string) =>
    setChosen((c) => Object.fromEntries(Object.entries(c).filter(([key]) => key !== id)));
  const filled = (l: Chosen) => (l.item.ft_in ? l.qty.trim() !== '' : Number(l.qty) > 0);
  const complete = lines.length > 0 && lines.every(filled);

  if (step === 1)
    return (
      <>
        <Head title={t('new.title')} sub={t('new.step1')} back="/m" />
        <div className="br-m-body with-cart">
          <ItemPicker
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
                  onChange={(v) => (!i.ft_in && v === '0' ? drop(i.id) : set(i, v))}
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
      const made = await send.mutateAsync({
        office: f.office,
        via: 'APP',
        gang: f.gang,
        requester: f.me,
        collector: who,
        work: {
          work_type: type.id,
          line_side: sides,
          km_from: String(parseKm(digitsOnly(kmFrom))),
          km_to: String(parseKm(digitsOnly(kmTo))),
          description: note.trim() || type.name_bn, // the paper needs a word on the work; typing is optional
        },
        lines: lines.map((l) => ({ item: l.item.id, qty: l.qty })),
      });
      void message.success(t('new.sent'));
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
