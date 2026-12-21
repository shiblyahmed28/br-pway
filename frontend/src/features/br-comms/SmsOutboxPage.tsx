import { Alert, Input, Table, Tag, Tooltip } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Outlet } from 'react-router';
import { useBrConfig } from '@/api/brConfig';
import type { SmsOutboxRow } from '@/api/brComms';
import { useSmsOutbox } from '@/api/brComms';
import { useCan } from '@/auth/useCan';
import { RequirePermission } from '@/routes/RequirePermission';
import { BR_COMMS_NS, registerBrCommsStrings } from './i18n';

registerBrCommsStrings();

/** The developer pages are open while the demo bar is on, and otherwise to people with `br.notify.log`. */
export function DevGate() {
  const config = useBrConfig();
  const can = useCan();
  if (config.data?.demo_mode || can('br.notify.log')) return <Outlet />;
  return <RequirePermission anyOf={['br.notify.log']} />;
}

const STATUS_COLOR = { MOCKED: 'gold', SENT: 'green', FAILED: 'red' } as const;

/** What the mock SMS adapter "sent": newest first, refreshed every few seconds. */
export default function SmsOutboxPage() {
  const { t, i18n } = useTranslation(BR_COMMS_NS);
  const [to, setTo] = useState('');
  const [page, setPage] = useState(1);
  const outbox = useSmsOutbox(to, page);
  const when = new Intl.DateTimeFormat(i18n.language === 'bn' ? 'bn-BD' : 'en-GB', {
    dateStyle: 'medium',
    timeStyle: 'medium',
    timeZone: 'Asia/Dhaka',
  });

  const columns: ColumnsType<SmsOutboxRow> = [
    {
      title: t('smsOutbox.col.time'),
      dataIndex: 'created_at',
      render: (v: string) => when.format(new Date(v)),
    },
    { title: t('smsOutbox.col.to'), dataIndex: 'to' },
    { title: t('smsOutbox.col.sender'), dataIndex: 'sender' },
    { title: t('smsOutbox.col.text'), dataIndex: 'text' },
    {
      title: t('smsOutbox.col.parts'),
      dataIndex: 'parts',
      render: (parts: number, row) => (
        <Tooltip title={t(`smsOutbox.encoding.${row.encoding}`)}>{parts}</Tooltip>
      ),
    },
    {
      title: t('smsOutbox.col.status'),
      dataIndex: 'status',
      render: (s: SmsOutboxRow['status']) => (
        <Tag color={STATUS_COLOR[s]}>{t(`smsOutbox.status.${s}`)}</Tag>
      ),
    },
  ];

  return (
    <div className="br-page">
      <h1>{t('smsOutbox.title')}</h1>
      <p>{t('smsOutbox.subtitle')}</p>
      <Input.Search
        allowClear
        placeholder={t('smsOutbox.search')}
        onSearch={(v) => {
          setTo(v.trim());
          setPage(1);
        }}
        style={{ maxWidth: 320, marginBottom: 12 }}
      />
      {outbox.isError ? <Alert type="error" showIcon message={t('smsOutbox.loadFailed')} /> : null}
      <Table
        rowKey="id"
        size="middle"
        loading={outbox.isLoading}
        scroll={{ x: 'max-content' }}
        columns={columns}
        dataSource={outbox.data?.results ?? []}
        locale={{ emptyText: t('smsOutbox.empty') }}
        pagination={{
          current: page,
          pageSize: 20,
          total: outbox.data?.count ?? 0,
          showSizeChanger: false,
          onChange: setPage,
        }}
      />
    </div>
  );
}
