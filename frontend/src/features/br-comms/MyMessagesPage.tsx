import { Alert, Table, Tag } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { MineRow } from '@/api/brComms';
import { useMyMessages } from '@/api/brComms';
import { errorText } from '@/api/errors';
import { BR_COMMS_NS, registerBrCommsStrings } from './i18n';

registerBrCommsStrings();

/** What the system sent to me on every channel, with what became of it (user menu, D-BR-061). */
export default function MyMessagesPage() {
  const { t, i18n } = useTranslation(BR_COMMS_NS);
  const [page, setPage] = useState(1);
  const mine = useMyMessages(page);
  const when = (v: string | null) =>
    v
      ? new Date(v).toLocaleString(i18n.language === 'bn' ? 'bn-BD' : 'en-GB', {
          timeZone: 'Asia/Dhaka',
        })
      : '';
  const columns: ColumnsType<MineRow> = [
    { title: t('mine.when'), render: (_, r) => when(r.sent_at ?? r.created_at) },
    {
      title: t('mine.channel'),
      render: (_, r) => <Tag>{t(`mine.ch.${r.channel}`, { defaultValue: r.channel })}</Tag>,
    },
    { title: t('mine.status'), dataIndex: 'status' },
    { title: t('mine.subject'), render: (_, r) => r.subject || r.body.slice(0, 80) },
  ];
  return (
    <div className="br-page">
      <h1>{t('mine.title')}</h1>
      <p>{t('mine.subtitle')}</p>
      {mine.isError ? <Alert type="error" showIcon message={errorText(mine.error)} /> : null}
      <Table
        rowKey="id"
        size="middle"
        loading={mine.isLoading}
        columns={columns}
        dataSource={mine.data?.results ?? []}
        expandable={{
          expandedRowRender: (r) => <p style={{ whiteSpace: 'pre-wrap' }}>{r.body}</p>,
        }}
        locale={{ emptyText: t('mine.empty') }}
        pagination={{
          current: page,
          pageSize: 20,
          total: mine.data?.count ?? 0,
          showSizeChanger: false,
          onChange: setPage,
        }}
      />
    </div>
  );
}
