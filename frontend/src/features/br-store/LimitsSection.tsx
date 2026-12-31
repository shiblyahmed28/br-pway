import {
  App as AntApp,
  Button,
  Checkbox,
  Input,
  Modal,
  Popconfirm,
  Select,
  Table,
  Tag,
  Upload,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  downloadLimits,
  LIMIT_POSTS,
  useCopyLimits,
  useImportLimits,
  useLimits,
  useRemoveLimit,
  useSaveLimit,
} from '@/api/brLimits';
import type { Limit, LimitImport, LimitInput } from '@/api/brLimits';
import { fetchEmployees } from '@/api/brOrg';
import { useItemChoices } from '@/api/brStoreSettings';
import type { PoolRef, StoreOffice } from '@/api/brStoreSettings';
import { errorText } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from './i18n';
import { limitNumber } from './LimitText';

type Field = 'per_issue' | 'per_month';
const FIELDS: Field[] = ['per_issue', 'per_month'];
const EVERY = '*'; // the choice "every store" (an empty value would show the placeholder)

const trim = (v: string | null) => (v === null ? '' : String(Number(v)));

/** Limits per post and person (docs/WORKFLOW.md, "How limits work"): those for every store and those of one store;
 *  add, change, remove, copy to other stores, and the whole list as Excel, out and in. */
export function LimitsSection({ offices, pools }: { offices: StoreOffice[]; pools: PoolRef[] }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const lang = i18n.language === 'bn' ? 'bn' : 'en';
  const num = (v: string | number) => localizeDigits(String(v), i18n.language);
  const [picked, setPicked] = useState(EVERY);
  const office = picked === EVERY ? '' : picked;
  const [find, setFind] = useState('');
  const limits = useLimits(office);
  const save = useSaveLimit();
  const remove = useRemoveLimit();
  const copy = useCopyLimits();
  const [editing, setEditing] = useState<Limit | 'new' | null>(null);
  const [copying, setCopying] = useState(false);
  const [excel, setExcel] = useState(false);
  const fail = (e: unknown) => void message.error(errorText(e));
  const whoOf = (r: Limit) => (r.post ? t(`limit.post.${r.post}`) : r[`employee_name_${lang}`]);
  const needle = find.trim().toLowerCase();
  const rows = (limits.data ?? []).filter((r) =>
    [whoOf(r), r.item_code, r.item_name_bn, r.item_name_en].some((x) =>
      x.toLowerCase().includes(needle),
    ),
  );

  const columns: ColumnsType<Limit> = [
    {
      title: t('settings.lim.col.who'),
      key: 'who',
      render: (_: unknown, r) =>
        r.post ? whoOf(r) : `${whoOf(r)} (${t('settings.lim.onePerson')})`,
    },
    {
      title: t('settings.lim.col.target'),
      key: 'target',
      render: (_: unknown, r) =>
        r.item ? (
          <span>
            {r[`item_name_${lang}`] || r.item_name_bn}{' '}
            <span className="br-muted">{r.item_code}</span>
          </span>
        ) : (
          <Tag>{t(`pool.${r.pool_code}`)}</Tag>
        ),
    },
    ...FIELDS.map((f) => ({
      title: t(`settings.lim.col.${f}`),
      dataIndex: f,
      align: 'right' as const,
      render: (v: string | null) => (v === null ? '—' : limitNumber(v, i18n.language)),
    })),
    {
      title: '',
      key: 'actions',
      render: (_: unknown, r) => (
        <span className="br-set-actions">
          <Button size="small" onClick={() => setEditing(r)}>
            {t('settings.edit')}
          </Button>
          <Popconfirm
            title={t('settings.lim.removeAsk')}
            okText={t('settings.remove')}
            cancelText={t('settings.cancel')}
            onConfirm={() => remove.mutate(r.id, { onError: fail })}
          >
            <Button
              size="small"
              danger
              aria-label={`${t('settings.remove')} ${whoOf(r)} ${r.item_code || r.pool_code}`}
            >
              {t('settings.remove')}
            </Button>
          </Popconfirm>
        </span>
      ),
    },
  ];

  return (
    <div className="br-set-card" id="s-lim">
      <h2>{t('settings.lim.title')}</h2>
      <p className="br-set-note">{t('settings.lim.help')}</p>
      <div className="br-set-bar">
        <Select
          showSearch
          optionFilterProp="label"
          style={{ minWidth: 280 }}
          value={picked}
          aria-label={t('settings.lim.office')}
          onChange={setPicked}
          options={[
            { value: EVERY, label: t('settings.lim.every') },
            ...offices.map((o) => ({ value: o.key, label: `${o[`name_${lang}`]} (${o.key})` })),
          ]}
        />
        <Input
          allowClear
          style={{ width: 220 }}
          value={find}
          aria-label={t('settings.lim.find')}
          placeholder={t('settings.lim.find')}
          onChange={(e) => setFind(e.target.value)}
        />
        <Button onClick={() => setCopying(true)} disabled={!limits.data?.some((r) => r.post)}>
          {t('settings.lim.copy')}
        </Button>
        <Button onClick={() => void downloadLimits().catch(fail)}>
          {t('settings.lim.excelOut')}
        </Button>
        <Button onClick={() => setExcel(true)}>{t('settings.lim.excelIn')}</Button>
        <Button type="primary" onClick={() => setEditing('new')}>
          {t('settings.lim.add')}
        </Button>
      </div>
      <Table
        rowKey="id"
        size="small"
        loading={limits.isLoading}
        columns={columns}
        dataSource={rows}
        pagination={{ pageSize: 20, hideOnSinglePage: true }}
        locale={{ emptyText: t(office ? 'settings.lim.empty' : 'settings.lim.emptyEvery') }}
      />
      {editing ? (
        <LimitModal
          key={editing === 'new' ? 'new' : editing.id}
          pools={pools}
          limit={editing === 'new' ? null : editing}
          title={editing === 'new' ? '' : whoOf(editing)}
          onClose={() => setEditing(null)}
          onSave={(body, id) =>
            save.mutate(
              { id, body: id ? body : { ...body, office } },
              { onSuccess: () => setEditing(null), onError: fail },
            )
          }
        />
      ) : null}
      {excel ? <ExcelModal onClose={() => setExcel(false)} /> : null}
      {copying ? (
        <CopyModal
          from={office}
          offices={offices}
          onClose={() => setCopying(false)}
          onCopy={(to, replace) =>
            copy.mutate(
              { from_office: office, to_offices: to, replace },
              {
                onSuccess: (r) => {
                  void message.success(
                    t('settings.lim.copied', {
                      created: num(r.created),
                      replaced: num(r.replaced),
                      skipped: num(r.skipped),
                    }),
                  );
                  setCopying(false);
                },
                onError: fail,
              },
            )
          }
        />
      ) : null}
    </div>
  );
}

const PERSON = 'PERSON';

function LimitModal({
  pools,
  limit,
  title,
  onClose,
  onSave,
}: {
  pools: PoolRef[];
  limit: Limit | null;
  title: string;
  onClose: () => void;
  onSave: (body: LimitInput, id?: string) => void;
}) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const lang = i18n.language === 'bn' ? 'bn' : 'en';
  const [who, setWho] = useState<string>('MATE');
  const [person, setPerson] = useState<string | null>(null);
  const [personSearch, setPersonSearch] = useState('');
  const [target, setTarget] = useState<'item' | 'pool'>('item');
  const [item, setItem] = useState<string | null>(null);
  const [pool, setPool] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const choices = useItemChoices(search);
  const people = useQuery({
    queryKey: ['br-limits', 'people', personSearch],
    enabled: who === PERSON && personSearch.trim().length >= 2,
    queryFn: () => fetchEmployees({ q: personSearch.trim(), page_size: '20' }),
  });
  const [values, setValues] = useState<Record<Field, string>>({
    per_issue: trim(limit?.per_issue ?? null),
    per_month: trim(limit?.per_month ?? null),
  });
  const chosen =
    limit !== null || (who !== PERSON || person ? (target === 'item' ? item : pool) : null);
  const ready = Boolean(chosen) && FIELDS.some((f) => values[f].trim() !== '');

  const submit = () => {
    const numbers = Object.fromEntries(
      FIELDS.map((f) => [f, values[f].trim() === '' ? null : values[f].trim()]),
    );
    if (limit) return onSave(numbers, limit.id);
    onSave({
      ...numbers,
      ...(who === PERSON ? { employee: person } : { post: who }),
      ...(target === 'item' ? { item } : { pool }),
    });
  };

  return (
    <Modal
      open
      title={
        limit
          ? `${t('settings.lim.editTitle')}: ${title}, ${limit.item_code || t(`pool.${limit.pool_code}`)}`
          : t('settings.lim.add')
      }
      okText={t('settings.save')}
      cancelText={t('settings.cancel')}
      okButtonProps={{ disabled: !ready }}
      onOk={submit}
      onCancel={onClose}
    >
      {!limit ? (
        <>
          <div className="br-set-field">
            <label>{t('settings.lim.col.who')}</label>
            <Select
              style={{ width: '100%' }}
              value={who}
              aria-label={t('settings.lim.col.who')}
              onChange={setWho}
              options={[
                ...LIMIT_POSTS.map((p) => ({ value: p as string, label: t(`limit.post.${p}`) })),
                { value: PERSON, label: t('settings.lim.onePerson') },
              ]}
            />
            {who === PERSON ? (
              <Select
                showSearch
                filterOption={false}
                style={{ width: '100%', marginTop: 8 }}
                value={person}
                placeholder={t('settings.lim.pickPerson')}
                aria-label={t('settings.lim.pickPerson')}
                onSearch={setPersonSearch}
                onChange={setPerson}
                options={(people.data?.results ?? []).map((p) => ({
                  value: p.id,
                  label: `${p[`name_${lang}`]} (${p.office})`,
                }))}
              />
            ) : null}
          </div>
          <Select
            style={{ width: 160, marginBottom: 8 }}
            value={target}
            aria-label={t('settings.lim.target')}
            onChange={setTarget}
            options={[
              { value: 'item', label: t('settings.lim.byItem') },
              { value: 'pool', label: t('settings.lim.byPool') },
            ]}
          />
          {target === 'item' ? (
            <Select
              showSearch
              filterOption={false}
              style={{ width: '100%', marginBottom: 12 }}
              value={item}
              placeholder={t('settings.lim.pickItem')}
              aria-label={t('settings.lim.pickItem')}
              onSearch={setSearch}
              onChange={setItem}
              options={(choices.data ?? []).map((i) => ({
                value: i.id,
                label: `${i.name_bn} ${i.code}`,
              }))}
            />
          ) : (
            <Select
              style={{ width: '100%', marginBottom: 12 }}
              value={pool}
              placeholder={t('settings.lim.pickPool')}
              aria-label={t('settings.lim.pickPool')}
              onChange={setPool}
              options={pools.map((p) => ({ value: p.id, label: t(`pool.${p.code}`) }))}
            />
          )}
        </>
      ) : null}
      {FIELDS.map((f) => (
        <div className="br-set-field" key={f}>
          <label htmlFor={`lim-${f}`}>{t(`settings.lim.col.${f}`)}</label>
          <Input
            id={`lim-${f}`}
            inputMode="decimal"
            value={values[f]}
            onChange={(e) => setValues({ ...values, [f]: e.target.value })}
          />
        </div>
      ))}
      <p className="br-set-note">{t('settings.lim.blank')}</p>
    </Modal>
  );
}

/** Excel in: the file is looked at first, the page shows every change and every wrong row, and only then it is saved. */
function ExcelModal({ onClose }: { onClose: () => void }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const upload = useImportLimits();
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<LimitImport | null>(null);
  const num = (v: string | number | null) => (v === null ? '—' : limitNumber(v, i18n.language));
  const send = (given: File, check: boolean) =>
    upload.mutate(
      { file: given, check },
      {
        onSuccess: (r) => {
          setReport(r);
          setFile(given);
          if (r.saved) {
            void message.success(
              t('settings.lim.excelSaved', { created: num(r.created), changed: num(r.changed) }),
            );
            onClose();
          }
        },
        onError: (e) => {
          setReport(null);
          void message.error(errorText(e));
        },
      },
    );
  const news = report?.changes.filter((c) => c.action !== 'same') ?? [];
  return (
    <Modal
      open
      width={860}
      title={t('settings.lim.excelIn')}
      okText={t('settings.lim.excelSave')}
      cancelText={t('settings.cancel')}
      okButtonProps={{
        disabled: !file || !report || report.errors.length > 0 || news.length === 0,
        loading: upload.isPending,
      }}
      onOk={() => file && send(file, false)}
      onCancel={onClose}
    >
      <p>{t('settings.lim.excelHelp')}</p>
      <Upload
        accept=".xlsx"
        showUploadList={false}
        beforeUpload={(given: File) => {
          send(given, true);
          return false;
        }}
      >
        <Button loading={upload.isPending}>{t('settings.lim.excelPick')}</Button>
      </Upload>
      {report ? (
        <div role="status" style={{ marginTop: 12 }}>
          <p>
            <b>
              {report.errors.length > 0
                ? t('settings.lim.excelWrong', { n: num(report.errors.length) })
                : t('settings.lim.excelLooked', {
                    created: num(report.created),
                    changed: num(report.changed),
                    same: num(report.same),
                  })}
            </b>
          </p>
          <ul>
            {report.errors.map((e) => (
              <li key={e.row}>
                {t('settings.lim.excelRow', {
                  row: num(e.row),
                  why: t(`settings.lim.wrong.${e.column}`, { defaultValue: e.column }),
                })}
              </li>
            ))}
          </ul>
          {report.errors.length === 0 && news.length > 0 ? (
            <Table
              rowKey="row"
              size="small"
              pagination={{ pageSize: 10, hideOnSinglePage: true }}
              dataSource={news}
              columns={[
                {
                  title: t('settings.lim.office'),
                  dataIndex: 'store',
                  render: (v: string) => v || t('settings.lim.every'),
                },
                {
                  title: t('settings.lim.col.who'),
                  key: 'who',
                  render: (_, r) => r.post || localizeDigits(r.person_mobile, i18n.language),
                },
                {
                  title: t('settings.lim.col.target'),
                  key: 'what',
                  render: (_, r) => r.item_code || r.category,
                },
                ...FIELDS.map((f) => ({
                  title: t(`settings.lim.col.${f}`),
                  key: f,
                  align: 'right' as const,
                  render: (_: unknown, r: LimitImport['changes'][number]) =>
                    r.was && Number(r.was[f]) !== Number(r[f])
                      ? `${num(r.was[f])} → ${num(r[f])}`
                      : num(r[f]),
                })),
              ]}
            />
          ) : null}
        </div>
      ) : null}
    </Modal>
  );
}

function CopyModal({
  from,
  offices,
  onClose,
  onCopy,
}: {
  from: string;
  offices: StoreOffice[];
  onClose: () => void;
  onCopy: (to: string[], replace: boolean) => void;
}) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const lang = i18n.language === 'bn' ? 'bn' : 'en';
  const [to, setTo] = useState<string[]>([]);
  const [replace, setReplace] = useState(false);
  return (
    <Modal
      open
      title={t('settings.lim.copy')}
      okText={t('settings.lim.copyDo')}
      cancelText={t('settings.cancel')}
      okButtonProps={{ disabled: to.length === 0 }}
      onOk={() => onCopy(to, replace)}
      onCancel={onClose}
    >
      <Select
        mode="multiple"
        style={{ width: '100%' }}
        value={to}
        placeholder={t('settings.lim.copyTo')}
        aria-label={t('settings.lim.copyTo')}
        optionFilterProp="label"
        onChange={setTo}
        options={offices
          .filter((o) => o.key !== from)
          .map((o) => ({ value: o.key, label: `${o[`name_${lang}`]} (${o.key})` }))}
      />
      <Checkbox
        style={{ marginTop: 12 }}
        checked={replace}
        onChange={(e) => setReplace(e.target.checked)}
      >
        {t('settings.lim.replace')}
      </Checkbox>
      <p className="br-set-note">{t('settings.lim.copyNote')}</p>
    </Modal>
  );
}
