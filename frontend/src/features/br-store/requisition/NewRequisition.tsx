import { App as AntApp, Button, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useLookup, useStores } from '@/api/brDirectOut';
import { useCreateReq, useReqStep } from '@/api/brRequisitions';
import type { ReqDoc } from '@/api/brRequisitions';
import { useLimitCheck } from '@/api/brLimits';
import { errorText } from '@/api/errors';
import { parseKm } from '@/features/br-org/kmNotation';
import { localizeDigits } from '@/i18n/digits';
import { SIDES } from '../direct-out/state';
import { BR_STORE_NS } from '../i18n';
import { LimitText } from '../LimitText';
import { ItemSelect } from '../returns/ItemSelect';

interface Row {
  key: number;
  item?: string;
  qty: string;
}

/** The office writes a requisition for a person who asked by phone or on paper (`via` OFFICE). */
export function NewRequisition({
  onDone,
  onClose,
}: {
  onDone: (made: ReqDoc) => void;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const bn = i18n.language === 'bn';
  const stores = useStores();
  const [store, setStore] = useState<string>();
  const office = store ?? stores.data?.[0]?.key;
  const lookup = useLookup(office);
  const create = useCreateReq();
  const step = useReqStep();
  const [person, setPerson] = useState<string>();
  const [work, setWork] = useState({ type: '', side: [] as string[], from: '', to: '', text: '' });
  const [rows, setRows] = useState<Row[]>([{ key: 0, qty: '' }]);
  const people = lookup.data?.employees ?? [];
  const gang = lookup.data?.gangs.find((g) => g.members.some((m) => m.id === person));
  const filled = rows.filter((r) => r.item || r.qty.trim());
  const limitOf = useLimitCheck(
    office,
    person,
    rows.map((r) => ({ item: r.item ?? '', qty: r.qty })),
  );
  const ready =
    Boolean(office && person && work.type && work.text.trim()) &&
    filled.length > 0 &&
    filled.every((r) => r.item && r.qty.trim());

  const save = async (send: boolean) => {
    if (!office || !person) return;
    let made: ReqDoc;
    try {
      made = await create.mutateAsync({
        office,
        via: 'OFFICE',
        requester: person,
        gang: gang?.id ?? '',
        work: {
          work_type: work.type,
          line_side: work.side,
          km_from: String(parseKm(work.from)),
          km_to: String(parseKm(work.to)),
          description: work.text,
        },
        lines: filled.map((r) => ({ item: r.item ?? '', qty: r.qty })),
      });
    } catch (error) {
      void message.error(errorText(error));
      return;
    }
    // From here the draft exists: a refused send leaves it in Drafts, where it can be sent again.
    try {
      if (send) made = await step.mutateAsync({ id: made.id, step: 'submit' });
      void message.success(t(send ? 'req.new.sent' : 'req.new.saved'));
    } catch (error) {
      void message.error(errorText(error));
    }
    onDone(made);
  };
  const edit = (key: number, part: Partial<Row>) =>
    setRows((all) => all.map((r) => (r.key === key ? { ...r, ...part } : r)));
  const busy = create.isPending || step.isPending;
  return (
    <section className="br-out-card" aria-label={t('req.new.title')}>
      <h2>{t('req.new.title')}</h2>
      <p className="br-out-hint">{t('req.new.hint')}</p>
      <div className="br-out-grid">
        {(stores.data?.length ?? 0) > 1 && (
          <label className="br-out-field">
            <span>{t('out.store')}</span>
            <Select
              aria-label={t('out.store')}
              value={office}
              onChange={(v) => {
                setStore(v);
                setPerson(undefined);
                setRows([{ key: 0, qty: '' }]);
              }}
              options={stores.data?.map((s) => ({
                value: s.key,
                label: bn ? s.name_bn : s.name_en,
              }))}
            />
          </label>
        )}
        <label className="br-out-field">
          <span>{t('req.new.person')}</span>
          <Select
            aria-label={t('req.new.person')}
            showSearch
            optionFilterProp="label"
            value={person}
            placeholder={t('out.choose')}
            onChange={setPerson}
            options={people.map((p) => ({
              value: p.id,
              label: `${bn ? p.name_bn : p.name_en} — ${bn ? p.designation_bn : p.designation_en}`,
            }))}
          />
          {gang && (
            <span className="br-out-hint">
              {t('out.receiver.gangNo', { n: localizeDigits(gang.number, i18n.language) })}
            </span>
          )}
        </label>
        <label className="br-out-field">
          <span>{t('out.work.type')}</span>
          <Select
            aria-label={t('out.work.type')}
            value={work.type || undefined}
            placeholder={t('out.choose')}
            onChange={(type) => setWork({ ...work, type })}
            options={lookup.data?.work_types.map((w) => ({
              value: w.id,
              label: bn ? w.name_bn : w.name_en,
            }))}
          />
        </label>
        <label className="br-out-field">
          <span>{t('out.work.line')}</span>
          <Select
            mode="multiple"
            aria-label={t('out.work.line')}
            value={work.side}
            onChange={(side) => setWork({ ...work, side })}
            options={SIDES.map((s) => ({ value: s, label: t(`out.work.side.${s}`) }))}
          />
        </label>
        <label className="br-out-field">
          <span>{t('out.work.kmFrom')}</span>
          <Input
            aria-label={t('out.work.kmFrom')}
            value={work.from}
            onChange={(e) => setWork({ ...work, from: e.target.value })}
          />
        </label>
        <label className="br-out-field">
          <span>{t('out.work.kmTo')}</span>
          <Input
            aria-label={t('out.work.kmTo')}
            value={work.to}
            onChange={(e) => setWork({ ...work, to: e.target.value })}
          />
        </label>
      </div>
      <label className="br-out-field">
        <span>{t('out.work.description')}</span>
        <Input.TextArea
          aria-label={t('out.work.description')}
          rows={2}
          maxLength={300}
          value={work.text}
          onChange={(e) => setWork({ ...work, text: e.target.value })}
        />
      </label>
      {office &&
        rows.map((r, i) => {
          const n = localizeDigits(i + 1, i18n.language);
          return (
            <div className="br-out-grid" key={r.key}>
              <label className="br-out-field">
                <span>{`${t('out.items.item')} ${n}`}</span>
                <ItemSelect
                  office={office}
                  label={`${t('out.items.item')} ${n}`}
                  value={r.item}
                  onChange={(item) => edit(r.key, { item })}
                />
              </label>
              <label className="br-out-field">
                <span>{t('out.items.qty')}</span>
                <Input
                  aria-label={`${t('out.items.qty')} ${n}`}
                  value={r.qty}
                  onChange={(e) => edit(r.key, { qty: e.target.value })}
                />
                {r.item && <LimitText check={limitOf({ item: r.item })} />}
              </label>
              {rows.length > 1 && (
                <div className="br-out-actions">
                  <Button
                    aria-label={`${t('out.items.remove')} ${n}`}
                    onClick={() => setRows(rows.filter((x) => x.key !== r.key))}
                  >
                    {t('out.items.remove')}
                  </Button>
                </div>
              )}
            </div>
          );
        })}
      {rows.some((r) => r.item && limitOf({ item: r.item })?.over) && (
        <div className="br-out-alert warn" role="alert">
          {t('limit.ruleReq')}
        </div>
      )}
      <div className="br-out-actions">
        <Button
          onClick={() =>
            setRows([...rows, { key: Math.max(...rows.map((r) => r.key)) + 1, qty: '' }])
          }
        >
          {t('out.items.add')}
        </Button>
        <Button onClick={onClose}>{t('req.new.close')}</Button>
        <Button disabled={!ready || busy} onClick={() => void save(false)}>
          {t('req.new.draft')}
        </Button>
        <Button type="primary" disabled={!ready} loading={busy} onClick={() => void save(true)}>
          {t('req.new.send')}
        </Button>
      </div>
    </section>
  );
}
