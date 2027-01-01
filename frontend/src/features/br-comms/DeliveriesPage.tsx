import { DateField } from '@/components/ui/DateField';
import { Alert, App as AntApp, Button, Drawer, Input, Select, Table, Tag } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { resendDelivery, useDeliveries, useNotifyMatrix } from '@/api/brComms';
import type { DeliveryFilters, DeliveryRow, DeliveryStatus } from '@/api/brComms';
import { errorText } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { BR_COMMS_NS, registerBrCommsStrings } from './i18n';
import { eventName, kindLabel } from './notifyLabels';
import { openRow } from '@/components/ui/openRow';
import './br-comms.css';

registerBrCommsStrings();

const STATUS_COLOR: Record<DeliveryStatus, string> = {
  PENDING: 'blue',
  SENT: 'blue',
  FAILED: 'red',
  PENDING_DEVICE: 'default',
  SKIPPED: 'gold',
};
const STATUSES: DeliveryStatus[] = ['PENDING', 'SENT', 'FAILED', 'PENDING_DEVICE', 'SKIPPED'];
const CHANNELS = ['IN_APP', 'EMAIL', 'SMS', 'PUSH'] as const;

/** The delivery log: filters, a detail drawer, and "send again" for failed or skipped mail and SMS. */
export default function DeliveriesPage() {
  const { t, i18n } = useTranslation(BR_COMMS_NS);
  const { message } = AntApp.useApp();
  const client = useQueryClient();
  const matrix = useNotifyMatrix();
  const [filters, setFilters] = useState<DeliveryFilters>({});
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<DeliveryRow | null>(null);
  const log = useDeliveries(filters, page);
  const when = new Intl.DateTimeFormat(i18n.language === 'bn' ? 'bn-BD' : 'en-GB', {
    dateStyle: 'medium',
    timeStyle: 'medium',
    timeZone: 'Asia/Dhaka',
  });
  const resend = useMutation({
    mutationFn: resendDelivery,
    onSuccess: (row) => {
      setOpen(row);
      void client.invalidateQueries({ queryKey: ['br-comms', 'deliveries'] });
      void message.success(t('notify.deliveries.resent'));
    },
    onError: (error) => void message.error(errorText(error)),
  });
  const set = (patch: Partial<DeliveryFilters>) => {
    setFilters((current) => ({ ...current, ...patch }));
    setPage(1);
  };
  const names = new Map(
    (matrix.data?.events ?? []).map((e) => [e.code, eventName(e, i18n.language)]),
  );
  const canResend = (row: DeliveryRow) =>
    (row.channel === 'EMAIL' || row.channel === 'SMS') &&
    (row.status === 'FAILED' || row.status === 'SKIPPED') &&
    row.error !== 'has_app' && // the person got a push
    !row.address.startsWith('none:');

  const columns: ColumnsType<DeliveryRow> = [
    {
      title: t('notify.deliveries.col.time'),
      dataIndex: 'created_at',
      render: (v: string) => when.format(new Date(v)),
    },
    {
      title: t('notify.deliveries.col.event'),
      dataIndex: 'event_code',
      render: (code: string) => names.get(code) ?? code,
    },
    {
      title: t('notify.deliveries.col.recipient'),
      render: (_: unknown, row) => row.recipient_name || row.address,
    },
    {
      title: t('notify.deliveries.col.channel'),
      dataIndex: 'channel',
      render: (c: DeliveryRow['channel']) => t(`notify.channel.${c}`),
    },
    { title: t('notify.deliveries.col.office'), dataIndex: 'office_key' },
    {
      title: t('notify.deliveries.col.status'),
      dataIndex: 'status',
      render: (s: DeliveryStatus) => (
        <Tag color={STATUS_COLOR[s]}>{t(`notify.deliveries.status_.${s}`)}</Tag>
      ),
    },
  ];

  return (
    <div className="br-page">
      <h1>{t('notify.deliveries.title')}</h1>
      <p>{t('notify.deliveries.subtitle')}</p>
      <div className="br-templates-pick">
        <Select
          allowClear
          showSearch
          optionFilterProp="label"
          style={{ minWidth: 240 }}
          placeholder={t('notify.deliveries.event')}
          aria-label={t('notify.deliveries.event')}
          onChange={(v: string | undefined) => set({ event: v })}
          options={(matrix.data?.events ?? []).map((e) => ({
            value: e.code,
            label: eventName(e, i18n.language),
          }))}
        />
        <Select
          allowClear
          placeholder={t('notify.deliveries.channel')}
          aria-label={t('notify.deliveries.channel')}
          style={{ minWidth: 140 }}
          onChange={(v: string | undefined) => set({ channel: v })}
          options={CHANNELS.map((c) => ({ value: c, label: t(`notify.channel.${c}`) }))}
        />
        <Select
          allowClear
          placeholder={t('notify.deliveries.status')}
          aria-label={t('notify.deliveries.status')}
          style={{ minWidth: 160 }}
          onChange={(v: string | undefined) => set({ status: v })}
          options={STATUSES.map((s) => ({ value: s, label: t(`notify.deliveries.status_.${s}`) }))}
        />
        <DateField
          allowClear
          aria-label={t('notify.deliveries.from')}
          style={{ width: 150 }}
          value={filters.from}
          onChange={(day) => set({ from: day || undefined })}
        />
        <DateField
          allowClear
          aria-label={t('notify.deliveries.to')}
          style={{ width: 150 }}
          value={filters.to}
          onChange={(day) => set({ to: day || undefined })}
        />
        <Input.Search
          allowClear
          placeholder={t('notify.deliveries.search')}
          style={{ width: 260 }}
          onSearch={(v) => set({ q: v.trim() || undefined })}
        />
      </div>
      {log.isError ? (
        <Alert type="error" showIcon message={t('notify.deliveries.loadFailed')} />
      ) : null}
      <Table<DeliveryRow>
        rowKey="id"
        size="middle"
        loading={log.isLoading}
        scroll={{ x: 'max-content' }}
        columns={columns}
        dataSource={log.data?.results ?? []}
        locale={{ emptyText: t('notify.deliveries.empty') }}
        onRow={(row) => openRow(() => setOpen(row), row.id === open?.id)}
        pagination={{
          current: page,
          pageSize: 20,
          total: log.data?.count ?? 0,
          showSizeChanger: false,
          onChange: setPage,
        }}
      />
      <Drawer
        open={open !== null}
        onClose={() => setOpen(null)}
        title={t('notify.deliveries.detail')}
        styles={{ wrapper: { maxWidth: '100vw' } }}
      >
        {open ? (
          <div className="br-delivery-detail">
            <p>
              <strong>{names.get(open.event_code) ?? open.event_code}</strong>{' '}
              <Tag color={STATUS_COLOR[open.status]}>
                {t(`notify.deliveries.status_.${open.status}`)}
              </Tag>
            </p>
            <p>
              {t(`notify.channel.${open.channel}`)} · {open.recipient_name || open.address}
              {open.office_key ? ` · ${open.office_key}` : ''}
            </p>
            <p>
              {t('notify.deliveries.kindLabel')}: {kindLabel(t, open.recipient_kind)}
            </p>
            {open.subject ? <strong>{open.subject}</strong> : null}
            <pre>{open.body}</pre>
            <p>
              {t('notify.deliveries.attemptsLabel')}: {localizeDigits(open.attempts, i18n.language)}
              {open.sent_at ? ` · ${when.format(new Date(open.sent_at))}` : ''}
            </p>
            {open.error ? (
              <p className="br-otp-error">
                {t('notify.deliveries.errorLabel')}:{' '}
                {t(`notify.deliveries.error.${open.error}`, { defaultValue: open.error })}
              </p>
            ) : null}
            {open.ref_id ? (
              <p>
                {t('notify.deliveries.refLabel')}: {open.ref_type} {open.ref_id}
              </p>
            ) : null}
            {canResend(open) ? (
              <Button
                type="primary"
                loading={resend.isPending}
                onClick={() => resend.mutate(open.id)}
              >
                {t('notify.deliveries.resend')}
              </Button>
            ) : null}
          </div>
        ) : null}
      </Drawer>
    </div>
  );
}
