import { App as AntApp, Button, Input, Modal, Progress, Select, Tag } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { useStores } from '@/api/brDirectOut';
import { useCreatePr, usePrList, useUpdatePr, type PrDoc } from '@/api/brPurchase';
import { useTransferItems } from '@/api/brTransfer';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { localizeDigits } from '@/i18n/digits';
import { formatNumber } from '@/features/br-common/format';
import { LowItems } from './LowItems';
import { BR_PURCHASE_NS, registerBrPurchaseStrings } from './i18n';
import '../br-store/br-store.css';

registerBrPurchaseStrings();

const POOLS = ['IMP', 'SAR', 'CON', 'PET', 'RLF'];
interface Row {
  item: string;
  pool: string;
  qty: string;
  est_rate: string;
}

/** Purchase requisitions: the list with a status chip and the received progress, and the form for a new one. */
export default function PurchaseRequisitionPage() {
  const { t, i18n } = useTranslation(BR_PURCHASE_NS);
  const can = useCan();
  const list = usePrList();
  const [form, setForm] = useState(false);
  const mayWrite = can('br.pr.create');
  const stores = useStores(mayWrite);
  const [chosen, setChosen] = useState<string>();
  const office = chosen ?? stores.data?.[0]?.key;
  const bn = i18n.language === 'bn';
  const num = (v: number) => localizeDigits(v, i18n.language);
  return (
    <div className="br-page br-out">
      <h1>{t('title')}</h1>
      <p>{t('subtitle')}</p>
      {mayWrite && office && (
        <section className="br-out-card" aria-label={t('low.title')}>
          <h2>{t('low.title')}</h2>
          {(stores.data?.length ?? 0) > 1 && (
            <Select
              aria-label={t('form.office')}
              value={office}
              onChange={setChosen}
              options={stores.data?.map((s) => ({
                value: s.key,
                label: bn ? s.name_bn : s.name_en,
              }))}
            />
          )}
          <LowItems key={office} office={office} />
          <p>
            <Button onClick={() => setForm(true)}>{t('new')}</Button>{' '}
            <span className="br-out-hint">{t('low.other')}</span>
          </p>
        </section>
      )}
      <section className="br-out-card" aria-label={t('list.title')}>
        <h2>{t('list.title')}</h2>
        {(list.data?.results.length ?? 0) === 0 ? (
          <p className="br-out-hint">{t('list.none')}</p>
        ) : (
          <table className="br-table">
            <thead>
              <tr>
                <th>{t('list.no')}</th>
                <th>{t('list.store')}</th>
                <th>{t('list.why')}</th>
                <th className="num">{t('list.total')}</th>
                <th>{t('list.status')}</th>
                <th>{t('list.waits')}</th>
                <th>{t('list.received')}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {list.data?.results.map((r) => (
                <tr key={r.id}>
                  <td>{r.no}</td>
                  <td>{bn ? r.office.name_bn : r.office.name_en}</td>
                  <td>{r.justification}</td>
                  <td className="num">
                    {formatNumber(Number(r.est_total), i18n.language, 2)}
                    {r.missing_rates > 0 && (
                      <div className="br-pr-norate">
                        {t('rate.missing', { n: num(r.missing_rates) })}
                      </div>
                    )}
                  </td>
                  <td>
                    <Tag>{t(`status.${r.status}`)}</Tag>
                  </td>
                  <td>
                    {r.waiting
                      ? `${t(`step.${r.waiting.step}.now`)} · ${t('step.days', { n: num(r.waiting.days) })}`
                      : '—'}
                  </td>
                  <td style={{ minWidth: 120 }}>
                    <Progress
                      percent={r.percent}
                      size="small"
                      aria-label={t('list.received')}
                      format={(p) => `${num(p ?? 0)}%`}
                    />
                  </td>
                  <td>
                    <Link to={`/br/pr/${r.id}`}>{t('list.open')}</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      {form && <PrForm onClose={() => setForm(false)} />}
    </div>
  );
}

/** The form for a new requisition, or (with `edit`) for changing a draft or a draft sent back. */
export function PrForm({ onClose, edit }: { onClose: () => void; edit?: PrDoc }) {
  const { t, i18n } = useTranslation(BR_PURCHASE_NS);
  const { message } = AntApp.useApp();
  const stores = useStores();
  const create = useCreatePr();
  const update = useUpdatePr();
  const [office, setOffice] = useState<string | undefined>(edit?.office.key);
  const [why, setWhy] = useState(edit?.justification ?? '');
  const [q, setQ] = useState('');
  const items = useTransferItems(q);
  const [rows, setRows] = useState<Row[]>(
    edit
      ? edit.lines.map((l) => ({
          item: l.item,
          pool: l.pool,
          qty: String(l.qty),
          est_rate: l.est_rate === null ? '' : String(l.est_rate),
        }))
      : [{ item: '', pool: 'IMP', qty: '', est_rate: '' }],
  );
  const bn = i18n.language === 'bn';
  const store = office ?? stores.data?.[0]?.key;
  const patch = (i: number, part: Partial<Row>) =>
    setRows((r) => r.map((x, n) => (n === i ? { ...x, ...part } : x)));
  const save = async () => {
    const lines = rows.filter((r) => r.item && r.qty);
    if (!store || !why.trim() || lines.length === 0) return void message.error(t('form.required'));
    try {
      const body = {
        justification: why,
        lines: lines.map((l) => ({ ...l, est_rate: l.est_rate || undefined })),
      };
      if (edit) await update.mutateAsync({ id: edit.id, ...body });
      else await create.mutateAsync({ office: store, ...body });
      void message.success(t('form.saved'));
      onClose();
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <Modal open onCancel={onClose} title={t('form.title')} footer={null} destroyOnHidden>
      <div className="br-out-grid">
        <label className="br-out-field">
          <span>{t('form.office')}</span>
          <Select
            aria-label={t('form.office')}
            disabled={!!edit}
            value={store}
            onChange={setOffice}
            options={stores.data?.map((s) => ({ value: s.key, label: bn ? s.name_bn : s.name_en }))}
          />
        </label>
        <label className="br-out-field">
          <span>{t('form.why')}</span>
          <Input aria-label={t('form.why')} value={why} onChange={(e) => setWhy(e.target.value)} />
        </label>
        {rows.map((row, i) => (
          <div key={i} className="br-out-grid">
            <Select
              aria-label={t('form.item')}
              showSearch
              filterOption={false}
              value={row.item || undefined}
              placeholder={t('form.item')}
              onSearch={setQ}
              onChange={(item) => patch(i, { item })}
              options={[
                // after the matches: Enter takes the first one, which must not be the old choice
                ...(items.data?.results.map((x) => ({
                  value: x.id,
                  label: `${x.code} · ${bn ? x.name_bn : x.name_en}`,
                })) ?? []),
                ...(edit?.lines.map((l) => ({
                  value: l.item,
                  label: `${l.item_code} · ${bn ? l.item_name_bn : l.item_name_en}`,
                })) ?? []),
              ].filter((o, n, all) => all.findIndex((x) => x.value === o.value) === n)}
            />
            <Select
              aria-label={t('form.pool')}
              value={row.pool}
              onChange={(pool) => patch(i, { pool })}
              options={POOLS.map((p) => ({ value: p, label: t(`pool.${p}`) }))}
            />
            <Input
              aria-label={t('form.qty')}
              placeholder={t('form.qty')}
              value={row.qty}
              onChange={(e) => patch(i, { qty: e.target.value })}
            />
            <Input
              aria-label={t('form.rate')}
              placeholder={t('form.rate')}
              value={row.est_rate}
              onChange={(e) => patch(i, { est_rate: e.target.value })}
            />
          </div>
        ))}
        <Button
          onClick={() => setRows([...rows, { item: '', pool: 'IMP', qty: '', est_rate: '' }])}
        >
          {t('form.add')}
        </Button>
        <Button
          type="primary"
          loading={create.isPending || update.isPending}
          onClick={() => void save()}
        >
          {t('form.save')}
        </Button>
      </div>
    </Modal>
  );
}
