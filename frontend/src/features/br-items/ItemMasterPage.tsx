import { Unit } from '@/components/ui/Qty';
import { Button, Input, Select, Table } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { useItemMaster } from '@/api/brItems';
import type { MasterFilters, MasterRow } from '@/api/brItems';
import { useCan } from '@/auth/useCan';
import { LoadingState } from '@/components/states';
import { localizeDigits } from '@/i18n/digits';
import { ItemDrawer } from './ItemDrawer';
import { PoolChip } from './PoolChip';
import { BR_ITEMS_NS, registerBrItemsStrings } from './i18n';
import { GAUGES, POOLS } from './poolColors';
import './br-items.css';
import { ItemExcelPanel } from './ItemExcelPanel';

registerBrItemsStrings();

const KPIS = ['items', 'with_pools', 'with_sanction', 'with_papers'] as const;

/** The item master (docs/mockup/theme.html#items): KPI cards, filters, the list with pool chips, the item drawer. */
export default function ItemMasterPage() {
  const { t, i18n } = useTranslation(BR_ITEMS_NS);
  const can = useCan();
  const [filters, setFilters] = useState<MasterFilters>({ q: '', pool: '', gauge: '', page: 1 });
  const [open, setOpen] = useState<MasterRow | 'new' | null>(null);
  const [excel, setExcel] = useState(false);
  const list = useItemMaster(filters);
  const mayManage = can('br.items.manage');
  const num = (n: number | string | null) => (n === null ? '–' : localizeDigits(n, i18n.language));
  const set = (patch: Partial<MasterFilters>) =>
    setFilters((current) => ({ ...current, page: 1, ...patch }));

  const columns: ColumnsType<MasterRow> = [
    { title: t('master.col.code'), dataIndex: 'code', width: 150 },
    {
      title: t('master.col.name'),
      render: (_: unknown, row) => (
        <div>
          {row.name_bn}
          <div className="br-muted-small">{row.name_en}</div>
        </div>
      ),
    },
    {
      title: t('master.col.pools'),
      dataIndex: 'pools',
      render: (pools: string[]) => pools.map((p) => <PoolChip key={p} code={p} />),
    },
    {
      title: t('master.col.unit'),
      dataIndex: 'unit',
      render: (u: string) => <Unit code={u} />,
    },
    {
      title: t('master.col.sanction'),
      dataIndex: 'sanction_scale_default',
      align: 'right',
      render: (v: string | null) => num(v === null ? null : Number(v)),
    },
    {
      title: t('master.col.reorder'),
      dataIndex: 'reorder_default',
      align: 'right',
      render: (v: string | null) => num(v === null ? null : Number(v)),
    },
    {
      title: t('master.col.docs'),
      dataIndex: 'docs',
      align: 'right',
      render: (n: number) => (n > 0 ? num(n) : ''),
    },
    {
      title: '',
      width: 90,
      render: (_: unknown, row) => (
        <Button size="small" onClick={() => setOpen(row)}>
          {mayManage ? t('master.edit') : t('master.view')}
        </Button>
      ),
    },
  ];

  if (list.isLoading) return <LoadingState />;
  const data = list.data;
  return (
    <div className="br-page br-master">
      <h1>{t('master.title')}</h1>
      <p>{t('master.subtitle')}</p>
      <div className="br-cleanup-bar">
        <span className="br-cleanup-spacer" />
        {mayManage ? (
          <>
            <Button onClick={() => setExcel(true)}>{t('master.excel')}</Button>
            <Link to="/admin/imports">
              <Button>{t('master.import')}</Button>
            </Link>
            <Link to="/br/items/cleanup">
              <Button>{t('master.cleanup')}</Button>
            </Link>
            <Button type="primary" onClick={() => setOpen('new')}>
              {t('master.new')}
            </Button>
          </>
        ) : null}
      </div>
      <div className="br-cleanup-tiles">
        {KPIS.map((key) => (
          <div key={key} className="br-cleanup-tile">
            <strong>{num(data?.kpis[key] ?? 0)}</strong>
            <span>{t(`master.kpi.${key}`)}</span>
          </div>
        ))}
      </div>
      <div className="br-cleanup-bar">
        <Input.Search
          allowClear
          style={{ maxWidth: 300 }}
          placeholder={t('master.search')}
          aria-label={t('master.search')}
          onSearch={(q) => set({ q })}
        />
        <Select
          allowClear
          style={{ minWidth: 180 }}
          placeholder={t('master.pool')}
          aria-label={t('master.pool')}
          onChange={(v: string | undefined) => set({ pool: v ?? '' })}
          options={POOLS.map((p) => ({ value: p, label: t(`cleanup.pool.${p}`) }))}
        />
        <Select
          allowClear
          style={{ minWidth: 130 }}
          placeholder={t('master.gauge')}
          aria-label={t('master.gauge')}
          onChange={(v: string | undefined) => set({ gauge: v ?? '' })}
          options={GAUGES.filter((g) => g !== 'NA').map((g) => ({ value: g, label: g }))}
        />
      </div>
      <Table<MasterRow>
        size="small"
        rowKey="id"
        columns={columns}
        dataSource={data?.results ?? []}
        loading={list.isFetching}
        scroll={{ x: 'max-content' }}
        locale={{ emptyText: t('master.empty') }}
        pagination={{
          current: filters.page,
          pageSize: 25,
          total: data?.count ?? 0,
          showSizeChanger: false,
          onChange: (page) => setFilters((current) => ({ ...current, page })),
        }}
      />
      <ItemExcelPanel open={excel} onClose={() => setExcel(false)} />
      {open ? (
        <ItemDrawer item={open === 'new' ? null : open} onClose={() => setOpen(null)} />
      ) : null}
    </div>
  );
}
