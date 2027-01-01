import { App as AntApp, Button, Input, Select, Table, Tag } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { downloadMemoPaper, downloadRegister, PAPER_KINDS, useMemoRegister } from '@/api/brMemo';
import type { MemoEntry } from '@/api/brMemo';
import { errorText } from '@/api/errors';
import { ErrorState } from '@/components/states';
import { formatDay, todayInDhaka } from '@/features/br-common/date';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import './br-store.css';

registerBrStoreStrings();

const FIRST_YEAR = 2026;
const NONE = { kind: '', state: '', year: '', q: '' };

/** The register of memo numbers: every number that was given, to whom, and which are cancelled. */
export default function MemoRegisterPage() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const lang = i18n.language === 'bn' ? 'bn' : 'en';
  const [filter, setFilter] = useState(NONE);
  const [page, setPage] = useState(1);
  const rows = useMemoRegister({ ...filter, page, page_size: 20 });
  const fail = (e: unknown) => void message.error(errorText(e));
  const set = (patch: Partial<typeof NONE>) => {
    setFilter({ ...filter, ...patch });
    setPage(1);
  };
  const thisYear = Number(todayInDhaka().slice(0, 4));
  const years = Array.from({ length: Math.max(thisYear - FIRST_YEAR, 0) + 1 }, (_, i) =>
    String(thisYear - i),
  );

  const columns: ColumnsType<MemoEntry> = [
    {
      title: t('memo.number'),
      dataIndex: 'number',
      render: (v: string) => localizeDigits(v, i18n.language),
    },
    { title: t('memo.paper'), dataIndex: 'kind', render: (k) => t(`memo.kind.${k}`) },
    {
      title: t('memo.date'),
      dataIndex: 'date',
      render: (v: string) => formatDay(v, i18n.language),
    },
    { title: t('memo.store'), dataIndex: `office_name_${lang}` },
    { title: t('memo.receiver'), dataIndex: `receiver_${lang}` },
    {
      title: t('memo.state'),
      dataIndex: 'state',
      render: (s: MemoEntry['state'], r) => (
        <>
          <Tag color={s === 'CANCELLED' ? 'red' : 'blue'}>{t(`memo.is.${s}`)}</Tag>
          {r.cancel_reason ? (
            <div className="br-muted">{lang === 'bn' ? r.cancel_reason : r.cancel_reason_en}</div>
          ) : null}
        </>
      ),
    },
    {
      title: '',
      key: 'open',
      render: (_: unknown, r) =>
        r.link ? (
          <Button
            size="small"
            aria-label={`${t('memo.open')} ${r.number}`}
            onClick={() => void downloadMemoPaper(r).catch(fail)}
          >
            {t('memo.open')}
          </Button>
        ) : null,
    },
  ];

  return (
    <div className="br-page">
      <h1>{t('memo.title')}</h1>
      <p>{t('memo.subtitle')}</p>
      <div className="br-set-bar">
        <Input.Search
          allowClear
          style={{ width: 280 }}
          aria-label={t('memo.find')}
          placeholder={t('memo.find')}
          onSearch={(q) => set({ q: q.trim() })}
        />
        <Select
          style={{ width: 180 }}
          value={filter.kind}
          aria-label={t('memo.paper')}
          onChange={(kind) => set({ kind })}
          options={[
            { value: '', label: t('memo.everyPaper') },
            ...PAPER_KINDS.map((k) => ({ value: k as string, label: t(`memo.kind.${k}`) })),
          ]}
        />
        <Select
          style={{ width: 160 }}
          value={filter.state}
          aria-label={t('memo.state')}
          onChange={(state) => set({ state })}
          options={[
            { value: '', label: t('memo.everyState') },
            ...['GIVEN', 'CANCELLED'].map((s) => ({ value: s, label: t(`memo.is.${s}`) })),
          ]}
        />
        <Select
          style={{ width: 140 }}
          value={filter.year}
          aria-label={t('memo.year')}
          onChange={(year) => set({ year })}
          options={[
            { value: '', label: t('memo.everyYear') },
            ...years.map((y) => ({ value: y, label: localizeDigits(y, i18n.language) })),
          ]}
        />
        <Button onClick={() => void downloadRegister(filter).catch(fail)}>{t('memo.excel')}</Button>
      </div>
      {rows.isError ? (
        <ErrorState
          title={t('memo.title')}
          text={errorText(rows.error)}
          onRetry={() => void rows.refetch()}
        />
      ) : (
        <Table
          rowKey="id"
          size="small"
          loading={rows.isLoading}
          columns={columns}
          dataSource={rows.data?.results ?? []}
          scroll={{ x: 'max-content' }}
          locale={{ emptyText: t('memo.empty') }}
          pagination={{
            current: page,
            pageSize: 20,
            total: rows.data?.count ?? 0,
            onChange: setPage,
            hideOnSinglePage: true,
            showSizeChanger: false,
          }}
        />
      )}
    </div>
  );
}
