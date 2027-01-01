import { Alert, App as AntApp, Button, Select, Switch, Table, Tag } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { saveNotifyMatrix, useNotifyMatrix, useNotifyPosts } from '@/api/brComms';
import type { ChannelState, MatrixCellChange, MatrixEvent, NotifyChannel } from '@/api/brComms';
import { errorText } from '@/api/errors';
import { LoadingState } from '@/components/states';
import { localizeDigits } from '@/i18n/digits';
import { BR_COMMS_NS, registerBrCommsStrings } from './i18n';
import { eventName, kindLabel } from './notifyLabels';
import './br-comms.css';

registerBrCommsStrings();

interface Line {
  key: string;
  event: MatrixEvent;
  kind: string;
  first: boolean;
}

const keyOf = (code: string, kind: string, channel: string) => `${code}|${kind}|${channel}`;

/** What a channel really uses now: a mock sends nothing, and keys can be missing. */
function Provider({ state }: { state: ChannelState }) {
  const { t } = useTranslation(BR_COMMS_NS);
  if (state.missing.length > 0)
    return (
      <Tag color="red">
        {t('notify.matrix.keysMissing', { name: state.provider, keys: state.missing.join(', ') })}
      </Tag>
    );
  const mock = state.provider === 'mock';
  return (
    <Tag color={mock ? 'gold' : 'green'}>
      {mock ? t('notify.matrix.providerMock') : state.provider}
    </Tag>
  );
}

/** Admin: who is told about each event, on which channel (docs/modules/br_comms.md). Changes are saved together. */
export default function NotificationMatrixPage() {
  const { t, i18n } = useTranslation(BR_COMMS_NS);
  const { message } = AntApp.useApp();
  const client = useQueryClient();
  const matrix = useNotifyMatrix();
  const [edits, setEdits] = useState<Record<string, boolean>>({});
  const posts = useNotifyPosts();
  const [addEvent, setAddEvent] = useState<string>();
  const [addPost, setAddPost] = useState<string>();
  const save = useMutation({
    mutationFn: saveNotifyMatrix,
    onSuccess: (next) => {
      client.setQueryData(['br-comms', 'matrix'], next);
      setEdits({});
      void message.success(t('notify.matrix.saved'));
    },
    onError: (error) => void message.error(errorText(error)),
  });

  const data = matrix.data;
  const channels = data?.channels ?? [];
  const groups = useMemo(() => {
    const byModule = new Map<string, MatrixEvent[]>();
    for (const event of data?.events ?? []) {
      byModule.set(event.module, [...(byModule.get(event.module) ?? []), event]);
    }
    return [...byModule.entries()];
  }, [data]);

  if (matrix.isLoading) return <LoadingState />;
  if (matrix.isError || !data)
    return <Alert type="error" showIcon message={t('notify.matrix.loadFailed')} />;

  const value = (code: string, kind: string, channel: NotifyChannel, stored: boolean) =>
    edits[keyOf(code, kind, channel)] ?? stored;
  const toggle = (
    code: string,
    kind: string,
    channel: NotifyChannel,
    stored: boolean,
    on: boolean,
  ) =>
    setEdits((current) => {
      const next = { ...current };
      const key = keyOf(code, kind, channel);
      if (on === stored) delete next[key];
      else next[key] = on;
      return next;
    });
  const changes: MatrixCellChange[] = Object.entries(edits).map(([key, enabled]) => {
    const [event_code = '', recipient_kind = '', channel = ''] = key.split('|');
    return { event_code, recipient_kind, channel: channel as NotifyChannel, enabled };
  });

  const columnsFor = (): ColumnsType<Line> => [
    {
      title: t('notify.matrix.recipient'),
      key: 'who',
      render: (_: unknown, line) => (
        <div>
          {line.first ? (
            <strong>
              {eventName(line.event, i18n.language)}{' '}
              {line.event.admin_copy ? <Tag>{t('notify.matrix.adminCopy')}</Tag> : null}
            </strong>
          ) : null}
          <div>{kindLabel(t, line.kind)}</div>
        </div>
      ),
    },
    ...channels.map((channel) => ({
      title: t(`notify.channel.${channel}`),
      key: channel,
      width: 110,
      render: (_: unknown, line: Line) => {
        const stored =
          line.event.rows.find((r) => r.recipient_kind === line.kind)?.channels[channel] ?? false;
        return (
          <Switch
            size="small"
            checked={value(line.event.code, line.kind, channel, stored)}
            aria-label={`${eventName(line.event, i18n.language)} ${kindLabel(t, line.kind)} ${t(`notify.channel.${channel}`)}`}
            onChange={(on) => toggle(line.event.code, line.kind, channel, stored, on)}
          />
        );
      },
    })),
  ];

  return (
    <div className="br-page">
      <h1>{t('notify.matrix.title')}</h1>
      <p>{t('notify.matrix.subtitle')}</p>
      <p>{t('notify.matrix.rule')}</p>
      <p>
        {t('notify.matrix.smsProvider')}: <Provider state={data.state.sms} />{' '}
        {t('notify.matrix.smsUsed', {
          used: localizeDigits(data.state.sms.used_today, i18n.language),
          limit: localizeDigits(data.state.sms.daily_limit, i18n.language),
        })}
      </p>
      <p>
        {t('notify.matrix.pushProvider')}: <Provider state={data.state.push} />{' '}
        {t('notify.matrix.phones', { n: localizeDigits(data.state.push.phones, i18n.language) })}
      </p>
      <div className="br-matrix-bar">
        <Button
          type="primary"
          disabled={changes.length === 0}
          loading={save.isPending}
          onClick={() => save.mutate(changes)}
        >
          {t('notify.matrix.save')}
        </Button>
        <Button disabled={changes.length === 0} onClick={() => setEdits({})}>
          {t('notify.matrix.discard')}
        </Button>
        {changes.length > 0 ? (
          <span>
            {t('notify.matrix.pending', { n: localizeDigits(changes.length, i18n.language) })}
          </span>
        ) : null}
      </div>
      <div className="br-matrix-bar">
        <Select
          showSearch
          optionFilterProp="label"
          style={{ minWidth: 260 }}
          placeholder={t('notify.matrix.addEvent')}
          aria-label={t('notify.matrix.addEvent')}
          value={addEvent}
          onChange={setAddEvent}
          options={data.events
            .filter((e) => e.rows.some((r) => r.recipient_kind.startsWith('OFFICE_POST:')))
            .map((e) => ({ value: e.code, label: eventName(e, i18n.language) }))}
        />
        <Select
          showSearch
          optionFilterProp="label"
          style={{ minWidth: 220 }}
          placeholder={t('notify.matrix.addPost')}
          aria-label={t('notify.matrix.addPost')}
          value={addPost}
          onChange={setAddPost}
          options={(posts.data ?? []).map((p) => ({
            value: p.post,
            label: `${p.post} · ${i18n.language === 'bn' ? p.name_bn : p.name_en}`,
          }))}
        />
        <Button
          disabled={!addEvent || !addPost}
          loading={save.isPending}
          onClick={() => {
            if (!addEvent || !addPost) return;
            save.mutate(
              channels.map((channel) => ({
                event_code: addEvent,
                recipient_kind: `OFFICE_POST:${addPost}`,
                channel,
                enabled: false,
              })),
            );
            setAddPost(undefined);
          }}
        >
          {t('notify.matrix.addRow')}
        </Button>
      </div>
      {groups.map(([module, events]) => (
        <section key={module} className="br-matrix-module">
          <h2>{t(`notify.module.${module}`, { defaultValue: module })}</h2>
          <Table<Line>
            size="small"
            pagination={false}
            scroll={{ x: 'max-content' }}
            rowKey="key"
            columns={columnsFor()}
            dataSource={events.flatMap((event) =>
              event.rows.map((row, index) => ({
                key: `${event.code}|${row.recipient_kind}`,
                event,
                kind: row.recipient_kind,
                first: index === 0,
              })),
            )}
          />
        </section>
      ))}
    </div>
  );
}
