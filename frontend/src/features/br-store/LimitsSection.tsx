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
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  useCopyLimits,
  useItemChoices,
  useLimits,
  useRemoveLimit,
  useSaveLimit,
} from '@/api/brStoreSettings';
import type { Limit, LimitInput, PoolRef, StoreOffice, Tier } from '@/api/brStoreSettings';
import { errorText } from '@/api/errors';
import { formatNumber } from '@/features/br-common/format';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from './i18n';
import { RESOLVERS } from './ChainsSection';

type Field = 'per_issue_qty' | 'per_month_qty' | 'per_issue_value' | 'per_month_value';
const FIELDS: Field[] = ['per_issue_qty', 'per_month_qty', 'per_issue_value', 'per_month_value'];

const trim = (v: string | null) => (v === null ? '' : String(Number(v)));

/** Issue limits per store (theme.html#settings, "Issue limits"): one row per item or pool with the per-issue and
 *  per-month limits and the tiers above them; add, edit, remove, and copy to other stores. */
export function LimitsSection({ offices, pools }: { offices: StoreOffice[]; pools: PoolRef[] }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const lang = i18n.language === 'bn' ? 'bn' : 'en';
  const num = (v: string | number) => localizeDigits(String(v), i18n.language);
  const [office, setOffice] = useState<string | undefined>(offices[0]?.key);
  const limits = useLimits(office);
  const save = useSaveLimit();
  const remove = useRemoveLimit();
  const copy = useCopyLimits();
  const [editing, setEditing] = useState<Limit | 'new' | null>(null);
  const [copying, setCopying] = useState(false);
  const fail = (e: unknown) => void message.error(errorText(e));

  const columns: ColumnsType<Limit> = [
    {
      title: t('settings.lim.col.target'),
      key: 'target',
      render: (_: unknown, r) =>
        r.item ? (
          <span>
            {r.item_name_bn} <span className="br-muted">{r.item_code}</span>
          </span>
        ) : (
          <Tag>{t(`pool.${r.pool_code}`)}</Tag>
        ),
    },
    ...FIELDS.map((f) => ({
      title: t(`settings.lim.col.${f}`),
      dataIndex: f,
      align: 'right' as const,
      render: (v: string | null) =>
        v === null
          ? '—'
          : f.endsWith('_value')
            ? formatNumber(Number(v), i18n.language, 2)
            : num(trim(v)),
    })),
    {
      title: t('settings.lim.col.tiers'),
      dataIndex: 'tiers',
      render: (tiers: Tier[]) =>
        tiers.length
          ? tiers.map((x) => (
              <Tag color="purple" key={`${x.over_factor}-${x.resolver}`}>
                {t('settings.lim.tierText', {
                  n: num(x.over_factor),
                  who: t(`settings.resolver.${x.resolver}`),
                })}
              </Tag>
            ))
          : t('settings.lim.noTiers'),
    },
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
              aria-label={`${t('settings.remove')} ${r.item_code || r.pool_code}`}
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
      <div className="br-set-bar">
        <Select
          showSearch
          optionFilterProp="label"
          style={{ minWidth: 280 }}
          value={office}
          aria-label={t('settings.lim.office')}
          onChange={setOffice}
          options={offices.map((o) => ({ value: o.key, label: `${o[`name_${lang}`]} (${o.key})` }))}
        />
        <Button onClick={() => setCopying(true)} disabled={!limits.data?.length}>
          {t('settings.lim.copy')}
        </Button>
        <Button type="primary" onClick={() => setEditing('new')}>
          {t('settings.lim.add')}
        </Button>
      </div>
      <Table
        rowKey="id"
        size="small"
        loading={limits.isLoading}
        columns={columns}
        dataSource={limits.data ?? []}
        pagination={false}
        locale={{ emptyText: t('settings.lim.empty') }}
      />
      {editing && office ? (
        <LimitModal
          key={editing === 'new' ? 'new' : editing.id}
          office={office}
          pools={pools}
          limit={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
          onSave={(body, id) =>
            save.mutate({ id, body }, { onSuccess: () => setEditing(null), onError: fail })
          }
        />
      ) : null}
      {copying && office ? (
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

function LimitModal({
  office,
  pools,
  limit,
  onClose,
  onSave,
}: {
  office: string;
  pools: PoolRef[];
  limit: Limit | null;
  onClose: () => void;
  onSave: (body: LimitInput, id?: string) => void;
}) {
  const { t } = useTranslation(BR_STORE_NS);
  const [target, setTarget] = useState<'item' | 'pool'>(limit?.pool ? 'pool' : 'item');
  const [item, setItem] = useState<string | null>(limit?.item ?? null);
  const [pool, setPool] = useState<string | null>(limit?.pool ?? null);
  const [search, setSearch] = useState('');
  const choices = useItemChoices(search);
  const [values, setValues] = useState<Record<Field, string>>(
    Object.fromEntries(FIELDS.map((f) => [f, trim(limit?.[f] ?? null)])) as Record<Field, string>,
  );
  const [tiers, setTiers] = useState<Tier[]>(limit?.tiers ?? []);
  const itemOptions = [
    ...(limit?.item
      ? [{ value: limit.item, label: `${limit.item_name_bn} ${limit.item_code}` }]
      : []),
    ...(choices.data ?? []).map((i) => ({ value: i.id, label: `${i.name_bn} ${i.code}` })),
  ];

  const submit = () => {
    const body: LimitInput = {
      ...Object.fromEntries(
        FIELDS.map((f) => [f, values[f].trim() === '' ? null : values[f].trim()]),
      ),
      tiers,
    };
    if (!limit) {
      body.office = office;
      if (target === 'item') body.item = item;
      else body.pool = pool;
    }
    onSave(body, limit?.id);
  };

  return (
    <Modal
      open
      title={limit ? t('settings.lim.editTitle') : t('settings.lim.add')}
      okText={t('settings.save')}
      cancelText={t('settings.cancel')}
      onOk={submit}
      onCancel={onClose}
    >
      {!limit ? (
        <>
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
              options={itemOptions}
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
      <div className="br-set-field">
        <label>{t('settings.lim.col.tiers')}</label>
        {tiers.length === 0 && <p>{t('settings.lim.noTiers')}</p>}
        {tiers.map((x, i) => (
          <div className="br-set-tier" key={i}>
            <span>{t('settings.lim.above')}</span>
            <Input
              style={{ width: 70 }}
              inputMode="decimal"
              value={x.over_factor}
              aria-label={`${t('settings.lim.factor')} ${i + 1}`}
              onChange={(e) =>
                setTiers(tiers.map((y, j) => (j === i ? { ...y, over_factor: e.target.value } : y)))
              }
            />
            <Select
              style={{ width: 200 }}
              value={x.resolver}
              aria-label={`${t('settings.lim.approver')} ${i + 1}`}
              options={RESOLVERS.map((r) => ({ value: r, label: t(`settings.resolver.${r}`) }))}
              onChange={(r: string) =>
                setTiers(tiers.map((y, j) => (j === i ? { ...y, resolver: r } : y)))
              }
            />
            <Button size="small" onClick={() => setTiers(tiers.filter((_, j) => j !== i))}>
              {t('settings.remove')}
            </Button>
          </div>
        ))}
        <Button
          size="small"
          onClick={() =>
            setTiers([
              ...tiers,
              { over_factor: tiers.length ? '3' : '1', resolver: 'sub_division' },
            ])
          }
        >
          {t('settings.lim.addTier')}
        </Button>
      </div>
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
    </Modal>
  );
}
