import { Alert, App as AntApp, Button, Input, Select, Tag } from 'antd';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  previewNotifyTemplate,
  resetNotifyTemplate,
  saveNotifyTemplate,
  useNotifyMatrix,
  useNotifyTemplates,
} from '@/api/brComms';
import type { WordingRow } from '@/api/brComms';
import { errorText } from '@/api/errors';
import { LoadingState } from '@/components/states';
import { localizeDigits } from '@/i18n/digits';
import { BR_COMMS_NS, registerBrCommsStrings } from './i18n';
import { eventName } from './notifyLabels';
import './br-comms.css';

registerBrCommsStrings();

type Channel = WordingRow['channel'];
type Lang = WordingRow['lang'];

/** Admin: edit the wording of one event on one channel in one language, with a live preview. */
export default function TemplatesPage() {
  const { t, i18n } = useTranslation(BR_COMMS_NS);
  const { message } = AntApp.useApp();
  const client = useQueryClient();
  const matrix = useNotifyMatrix();
  const templates = useNotifyTemplates();
  const [event, setEvent] = useState<string | undefined>();
  const [channel, setChannel] = useState<Channel>('SMS');
  const [lang, setLang] = useState<Lang>('bn');
  const [draft, setDraft] = useState<{ key: string; subject: string; body: string } | null>(null);

  const events = matrix.data?.events ?? [];
  const code = event ?? events[0]?.code;
  const row = useMemo(
    () =>
      templates.data?.results.find(
        (r) => r.event_code === code && r.channel === channel && r.lang === lang,
      ),
    [templates.data, code, channel, lang],
  );
  const key = `${code}|${channel}|${lang}|${row?.version ?? 0}`;
  // The editor shows the saved wording until the person types; a draft belongs to one (event, channel, language).
  const subject = draft?.key === key ? draft.subject : (row?.subject ?? '');
  const body = draft?.key === key ? draft.body : (row?.body ?? '');
  const edit = (next: { subject?: string; body?: string }) =>
    setDraft({ key, subject: next.subject ?? subject, body: next.body ?? body });

  const [debounced, setDebounced] = useState({ subject, body });
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced({ subject, body }), 400);
    return () => window.clearTimeout(timer);
  }, [subject, body]);
  const preview = useQuery({
    queryKey: ['br-comms', 'preview', code, channel, debounced],
    queryFn: () =>
      previewNotifyTemplate({
        event_code: code ?? '',
        channel,
        subject: debounced.subject,
        body: debounced.body,
      }),
    enabled: Boolean(code) && debounced.body.trim() !== '',
    retry: false,
    meta: { silent: true },
  });

  const refresh = () => client.invalidateQueries({ queryKey: ['br-comms', 'templates'] });
  const save = useMutation({
    mutationFn: () => saveNotifyTemplate({ event_code: code ?? '', channel, lang, subject, body }),
    onSuccess: () => {
      setDraft(null);
      void refresh();
      void message.success(t('notify.templates.saved'));
    },
    onError: (error) => void message.error(errorText(error)),
  });
  const reset = useMutation({
    mutationFn: () => resetNotifyTemplate({ event_code: code ?? '', channel, lang }),
    onSuccess: () => {
      setDraft(null);
      void refresh();
      void message.success(t('notify.templates.resetDone'));
    },
    onError: (error) => void message.error(errorText(error)),
  });

  if (matrix.isLoading || templates.isLoading) return <LoadingState />;
  if (matrix.isError || templates.isError)
    return <Alert type="error" showIcon message={t('notify.templates.loadFailed')} />;

  const sample = preview.data;
  return (
    <div className="br-page">
      <h1>{t('notify.templates.title')}</h1>
      <p>{t('notify.templates.subtitle', { name: '{{ name }}' })}</p>
      <div className="br-templates-pick">
        <Select
          aria-label={t('notify.templates.event')}
          style={{ minWidth: 280 }}
          value={code}
          onChange={setEvent}
          showSearch
          optionFilterProp="label"
          options={events.map((e) => ({ value: e.code, label: eventName(e, i18n.language) }))}
        />
        <Select
          aria-label={t('notify.templates.channel')}
          value={channel}
          onChange={setChannel}
          options={(['IN_APP', 'PUSH', 'SMS', 'EMAIL'] as const).map((c) => ({
            value: c,
            label: t(`notify.channel.${c}`),
          }))}
        />
        <Select
          aria-label={t('notify.templates.language')}
          value={lang}
          onChange={setLang}
          options={(['bn', 'en'] as const).map((l) => ({
            value: l,
            label: t(`notify.templates.${l}`),
          }))}
        />
        {row ? <Tag>{t(`notify.templates.source.${row.source}`)}</Tag> : null}
      </div>
      <div className="br-templates-grid">
        <div>
          {channel !== 'SMS' ? (
            <>
              <label htmlFor="br-tpl-subject">{t('notify.templates.subject')}</label>
              <Input
                id="br-tpl-subject"
                value={subject}
                onChange={(e) => edit({ subject: e.target.value })}
              />
            </>
          ) : null}
          <label htmlFor="br-tpl-body">{t('notify.templates.body')}</label>
          <Input.TextArea
            id="br-tpl-body"
            rows={8}
            value={body}
            onChange={(e) => edit({ body: e.target.value })}
          />
          <p className="br-otp-note">
            {channel === 'PUSH' ? (
              t('notify.templates.pushNote')
            ) : (
              <>
                {t('notify.templates.variables')}:{' '}
                {(row?.variables ?? []).map((name) => (
                  <Tag key={name}>{`{{ ${name} }}`}</Tag>
                ))}
              </>
            )}
          </p>
          <div className="br-matrix-bar">
            <Button
              type="primary"
              loading={save.isPending}
              disabled={body.trim() === ''}
              onClick={() => save.mutate()}
            >
              {t('notify.templates.save')}
            </Button>
            <Button
              loading={reset.isPending}
              disabled={row?.source !== 'custom'}
              onClick={() => reset.mutate()}
            >
              {t('notify.templates.reset')}
            </Button>
          </div>
        </div>
        <div className="br-templates-preview" aria-live="polite">
          <h2>{t('notify.templates.preview')}</h2>
          {preview.isError ? <p className="br-otp-error">{errorText(preview.error)}</p> : null}
          {sample ? (
            <>
              {sample.subject ? <strong>{sample.subject}</strong> : null}
              <pre>{sample.body}</pre>
              {sample.parts !== undefined ? (
                <p>
                  {t('notify.templates.segments', {
                    length: localizeDigits(sample.length ?? 0, i18n.language),
                    parts: localizeDigits(sample.parts, i18n.language),
                    encoding: sample.encoding,
                  })}
                </p>
              ) : null}
              <small>{t('notify.templates.previewHint')}</small>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
