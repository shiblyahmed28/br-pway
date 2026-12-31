import { App as AntApp, Button, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  downloadCountSheet,
  useAudit,
  useAudits,
  useCancelAudit,
  useSaveCounts,
  useStartAudit,
  useSubmitAudit,
  type AuditDoc,
  type AuditLineRow,
} from '@/api/brAudit';
import { useStores } from '@/api/brDirectOut';
import { errorText } from '@/api/errors';
import { ErrorState, LoadingState } from '@/components/states';
import { latinDigits, localizeDigits } from '@/i18n/digits';
import { FoundStock } from './FoundStock';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import { StorePicker } from './StorePicker';
import { ReversalButton } from './returns/ReversalButton';
import './br-store.css';

registerBrStoreStrings();

const POOLS = ['IMP', 'SAR', 'CON', 'PET', 'RLF'];
const ALL = '';

interface Edit {
  counted: string;
  reason: string;
}

/** Physical audit: freeze the system quantity, enter counts, send the differences for approval. */
export default function AuditPage() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const stores = useStores();
  const [picked, setPicked] = useState<string>();
  const office = picked ?? stores.data?.[0]?.key;
  const many = (stores.data?.length ?? 0) > 1;
  const storeName = (key: string) => {
    const found = stores.data?.find((s) => s.key === key);
    return found ? (i18n.language === 'bn' ? found.name_bn : found.name_en) : key;
  };
  const list = useAudits();
  const start = useStartAudit();
  const [pool, setPool] = useState(ALL);
  const [team, setTeam] = useState('');
  const [openId, setOpenId] = useState<string>();

  const begin = async () => {
    if (!office) return;
    try {
      const made = await start.mutateAsync({ office, pool: pool || undefined, team });
      setOpenId(made.id);
      void message.success(t('audit.start.done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <div className="br-page br-out">
      <h1>{t('audit.title')}</h1>
      <p>{t('audit.subtitle')}</p>
      <section className="br-out-card">
        <h2>{t('audit.start.title')}</h2>
        <StorePicker value={office} onChange={setPicked} />
        <div className="br-out-grid">
          <label className="br-out-field">
            <span>{t('audit.start.pool')}</span>
            <Select
              aria-label={t('audit.start.pool')}
              value={pool}
              onChange={setPool}
              options={[
                { value: ALL, label: t('audit.start.all') },
                ...POOLS.map((p) => ({ value: p, label: t(`pool.${p}`) })),
              ]}
            />
          </label>
          <label className="br-out-field grow">
            <span>{t('audit.start.team')}</span>
            <Input
              aria-label={t('audit.start.team')}
              value={team}
              onChange={(e) => setTeam(e.target.value)}
            />
          </label>
        </div>
        <div className="br-out-actions">
          <Button
            type="primary"
            disabled={!office}
            loading={start.isPending}
            onClick={() => void begin()}
          >
            {t('audit.start.go')}
          </Button>
        </div>
      </section>
      <section className="br-out-card">
        <h2>{t('audit.list')}</h2>
        <table className="br-out-table">
          <tbody>
            {list.data?.results.map((a) => (
              <tr key={a.id}>
                <td>{localizeDigits(a.ref_no, i18n.language)}</td>
                {many && <td>{storeName(a.office)}</td>}
                <td>{a.pool ? t(`pool.${a.pool}`) : t('audit.start.all')}</td>
                <td>{t(`audit.stage.${a.stage}`)}</td>
                <td className="num">{localizeDigits(a.difference_count, i18n.language)}</td>
                <td>
                  <Button size="small" onClick={() => setOpenId(a.id)}>
                    {t('audit.open')}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {openId && <Sheet id={openId} />}
    </div>
  );
}

const HELD_FOR: Record<string, string> = {
  'workflow.requisition': 'requisition',
  'br.direct_out': 'out',
};

function Sheet({ id }: { id: string }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const sheet = useAudit(id);
  const save = useSaveCounts();
  const send = useSubmitAudit();
  const cancel = useCancelAudit();
  const [edits, setEdits] = useState<Record<string, Edit>>({});
  const doc = sheet.data;
  if (sheet.isError) return <ErrorState title={errorText(sheet.error)} />;
  if (!doc) return <LoadingState />;
  const bn = i18n.language === 'bn';
  const open = doc.stage === 'COUNTING' || doc.stage === 'SENT_BACK';
  const shown = (row: AuditLineRow): Edit => ({
    counted:
      edits[row.id]?.counted ??
      (row.counted === null ? '' : localizeDigits(Number(row.counted), i18n.language)),
    reason: edits[row.id]?.reason ?? row.reason,
  });
  const gap = (row: AuditLineRow): number | null => {
    const raw = latinDigits(shown(row).counted);
    return raw === '' || Number.isNaN(Number(raw)) ? null : Number(raw) - Number(row.system);
  };
  const rows = () =>
    doc.lines
      .filter((x) => edits[x.id])
      .map((x) => ({ line: x.id, counted: shown(x).counted, reason: shown(x).reason }));
  const run = async (work: () => Promise<AuditDoc | void>, ok: string) => {
    try {
      await work();
      setEdits({});
      void message.success(ok);
      return true;
    } catch (error) {
      void message.error(errorText(error));
      return false;
    }
  };
  const change = (row: AuditLineRow, part: Partial<Edit>) =>
    setEdits((all) => ({ ...all, [row.id]: { ...shown(row), ...part } }));
  return (
    <section className="br-out-card">
      <h2>{localizeDigits(doc.ref_no, i18n.language)}</h2>
      <p className="br-out-hint">
        {t(`audit.stage.${doc.stage}`)} · {t('audit.chain')}
      </p>
      {doc.note && (
        <p role="alert" className="br-out-hint">
          {t('ret.note', { note: doc.note })}
        </p>
      )}
      {doc.moved_count > 0 && (
        <p role="alert" className="br-out-hint">
          {t('audit.movedAny', { n: localizeDigits(doc.moved_count, i18n.language) })}
        </p>
      )}
      {doc.released.length > 0 && (
        <div role="status">
          <h3>{t('audit.released.title')}</h3>
          <p className="br-out-hint">{t('audit.released.hint')}</p>
          <ul>
            {doc.released.map((r, i) => (
              <li key={i}>
                {`${r.item_code} · `}
                {t(`audit.released.of.${HELD_FOR[r.type] ?? 'other'}`, {
                  no: localizeDigits(r.number, i18n.language),
                })}
              </li>
            ))}
          </ul>
        </div>
      )}
      <table className="br-out-table">
        <thead>
          <tr>
            <th>{t('audit.col.item')}</th>
            <th>{t('audit.col.grade')}</th>
            <th className="num">{t('audit.col.system')}</th>
            <th className="num">{t('audit.col.counted')}</th>
            <th className="num">{t('audit.col.diff')}</th>
            <th>{t('audit.col.reason')}</th>
          </tr>
        </thead>
        <tbody>
          {doc.lines.map((row) => {
            const d = gap(row);
            return (
              <tr key={row.id}>
                <td>
                  {`${row.item_code} · ${bn ? row.item_name_bn : row.item_name_en}`}
                  <div className="br-out-hint">{t(`pool.${row.pool}`)}</div>
                  {row.moved && row.current !== null && (
                    <div className="br-out-hint">
                      {t('audit.moved', {
                        qty: localizeDigits(Number(row.current), i18n.language),
                      })}
                    </div>
                  )}
                </td>
                <td>{t(`out.grade.${row.grade}`)}</td>
                <td className="num">{localizeDigits(Number(row.system), i18n.language)}</td>
                <td className="num">
                  <Input
                    aria-label={`${t('audit.col.counted')} ${row.item_code} ${row.grade}`}
                    disabled={!open}
                    value={shown(row).counted}
                    onChange={(e) => change(row, { counted: e.target.value })}
                  />
                </td>
                <td className="num">{d === null ? '' : localizeDigits(d, i18n.language)}</td>
                <td>
                  <Input
                    aria-label={`${t('audit.col.reason')} ${row.item_code} ${row.grade}`}
                    disabled={!open}
                    value={shown(row).reason}
                    onChange={(e) => change(row, { reason: e.target.value })}
                  />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {open && (
        <FoundStock
          key={doc.id}
          office={doc.office}
          pool={doc.pool}
          pools={POOLS}
          busy={save.isPending}
          onAdd={(line) =>
            run(() => save.mutateAsync({ id: doc.id, lines: [...rows(), line] }), t('audit.saved'))
          }
        />
      )}
      <div className="br-out-actions">
        <Button onClick={() => void downloadCountSheet(doc.id, doc.ref_no)}>
          {t('audit.print')}
        </Button>
        {open && (
          <>
            <Button
              onClick={() =>
                void run(() => save.mutateAsync({ id: doc.id, lines: rows() }), t('audit.saved'))
              }
            >
              {t('audit.save')}
            </Button>
            <Button
              type="primary"
              onClick={() =>
                void run(async () => {
                  if (rows().length) await save.mutateAsync({ id: doc.id, lines: rows() });
                  const done = await send.mutateAsync(doc.id);
                  void message.info(done.stage === 'POSTED' ? t('audit.closed') : t('audit.sent'));
                }, t('audit.saved'))
              }
            >
              {t('audit.send')}
            </Button>
          </>
        )}
        {doc.adjusted && (
          <ReversalButton kind="count" paper={doc.id} number={doc.ref_no} reversal={doc.reversal} />
        )}
        {(open || doc.stage === 'WAITING') && (
          <Button
            danger
            onClick={() => void run(() => cancel.mutateAsync(doc.id), t('audit.cancel'))}
          >
            {t('audit.cancel')}
          </Button>
        )}
      </div>
    </section>
  );
}
