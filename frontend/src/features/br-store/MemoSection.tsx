import { DateField } from '@/components/ui/DateField';
import { App as AntApp, Button, Input, Modal, Select, Table } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { useMemoNumbers, usePreviewMemo, useRemoveMemo, useSaveMemo } from '@/api/brMemo';
import type { MemoInput, MemoKind, MemoNumber, MemoOverview, MemoStore } from '@/api/brMemo';
import { errorText } from '@/api/errors';
import { useReason } from '@/components/useReason';
import { ErrorState, LoadingState } from '@/components/states';
import { formatDay } from '@/features/br-common/date';
import { latinDigits, localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from './i18n';

/** The memo number of each store (docs/WORKFLOW.md, "Memo number management"): every part in its own field, a preview
 *  in Bangla digits before it is saved, the date it starts on and the numbers before it. */
export function MemoSection() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const lang = i18n.language === 'bn' ? 'bn' : 'en';
  const memo = useMemoNumbers();
  const remove = useRemoveMemo();
  const { ask, prompt } = useReason();
  const [find, setFind] = useState('');
  const [editing, setEditing] = useState<MemoStore | null>(null);
  const num = (v: string) => localizeDigits(v, i18n.language);

  if (memo.isLoading) return <LoadingState />;
  if (!memo.data)
    return (
      <ErrorState
        title={t('settings.memo.title')}
        text={errorText(memo.error)}
        onRetry={() => void memo.refetch()}
      />
    );

  const now = (s: MemoStore) => s.numbers.find((n) => n.kind === 'MAIN' && n.state === 'IN_FORCE');
  const needle = find.trim().toLowerCase();
  const stores = memo.data.stores.filter((s) =>
    [s.key, s.name_bn, s.name_en, ...s.numbers.map((n) => n.text)].some((x) =>
      x.toLowerCase().includes(latinDigits(needle)),
    ),
  );

  const history: ColumnsType<MemoNumber> = [
    { title: t('settings.memo.paper'), dataIndex: 'kind', render: (k) => t(`memo.kind.${k}`) },
    { title: t('memo.number'), dataIndex: 'text', render: num },
    {
      title: t('settings.memo.from'),
      dataIndex: 'valid_from',
      render: (v: string) => formatDay(v, i18n.language),
    },
    { title: t('memo.state'), dataIndex: 'state', render: (s) => t(`settings.memo.state.${s}`) },
    {
      title: '',
      key: 'remove',
      render: (_: unknown, n) =>
        n.removable ? (
          <Button
            size="small"
            aria-label={`${t('settings.remove')} ${n.text}`}
            onClick={() =>
              ask(`${t('settings.remove')}: ${num(n.text)}`, (reason) =>
                remove.mutate(
                  { id: n.id, reason },
                  { onError: (e) => void message.error(errorText(e)) },
                ),
              )
            }
          >
            {t('settings.remove')}
          </Button>
        ) : null,
    },
  ];

  const columns: ColumnsType<MemoStore> = [
    { title: t('settings.enf.office'), key: 'store', render: (_: unknown, s) => s[`name_${lang}`] },
    {
      title: t('memo.number'),
      key: 'number',
      render: (_: unknown, s) => {
        const main = now(s);
        return main ? num(main.text) : <b>{t('settings.memo.missing')}</b>;
      },
    },
    {
      title: '',
      key: 'set',
      render: (_: unknown, s) => (
        <Button
          size="small"
          aria-label={`${t('settings.memo.set')} ${s.key}`}
          onClick={() => setEditing(s)}
        >
          {t('settings.memo.set')}
        </Button>
      ),
    },
  ];

  return (
    <div className="br-set-card" id="s-num">
      <h2>{t('settings.memo.title')}</h2>
      <p className="br-set-note">{t('settings.memo.help')}</p>
      <div className="br-set-bar">
        <Input
          allowClear
          style={{ width: 280 }}
          value={find}
          aria-label={t('settings.memo.find')}
          placeholder={t('settings.memo.find')}
          onChange={(e) => setFind(e.target.value)}
        />
        <Link to="/br/memo-register">{t('settings.memo.register')}</Link>
        <Link to="/admin/settings/numbering">{t('settings.num.link')}</Link>
      </div>
      <Table
        rowKey="key"
        size="small"
        columns={columns}
        dataSource={stores}
        pagination={{ pageSize: 10, hideOnSinglePage: true, showSizeChanger: false }}
        expandable={{
          rowExpandable: (s) => s.numbers.length > 0,
          expandedRowRender: (s) => (
            <Table
              rowKey="id"
              size="small"
              columns={history}
              dataSource={s.numbers}
              pagination={false}
            />
          ),
        }}
      />
      {editing ? (
        <MemoModal data={memo.data} store={editing} onClose={() => setEditing(null)} />
      ) : null}
      {prompt}
    </div>
  );
}

function MemoModal({
  data,
  store,
  onClose,
}: {
  data: MemoOverview;
  store: MemoStore;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const lang = i18n.language === 'bn' ? 'bn' : 'en';
  const main = store.numbers.find((n) => n.kind === 'MAIN' && n.state === 'IN_FORCE');
  const [kind, setKind] = useState<MemoKind>('MAIN');
  const [digits, setDigits] = useState(main?.digits ?? 18);
  const [parts, setParts] = useState<Record<string, string>>(main?.parts ?? {});
  const [from, setFrom] = useState(data.today);
  const [reason, setReason] = useState('');
  const preview = usePreviewMemo();
  const save = useSaveMemo();
  const fields = data.formats[String(digits)] ?? [];
  const wrong = (f: { name: string; length: number }) =>
    !new RegExp(`^[0-9]{${f.length}}$`).test(latinDigits(parts[f.name] ?? ''));
  const complete = fields.length > 0 && !fields.some(wrong) && Boolean(from);
  const body: MemoInput = {
    office: store.key,
    kind,
    digits,
    parts: Object.fromEntries(fields.map((f) => [f.name, latinDigits(parts[f.name] ?? '')])),
    valid_from: from,
    reason: reason.trim(),
  };
  /** Any change makes the preview old: it is looked at again before saving. */
  const change = (run: () => void) => {
    run();
    preview.reset();
  };

  return (
    <Modal
      open
      width={720}
      title={`${t('settings.memo.set')}: ${store[`name_${lang}`]}`}
      okText={t('settings.save')}
      cancelText={t('settings.cancel')}
      okButtonProps={{ disabled: !preview.data || !reason.trim(), loading: save.isPending }}
      onOk={() =>
        save.mutate(body, {
          onSuccess: () => {
            void message.success(t('settings.saved'));
            onClose();
          },
          onError: (e) => void message.error(errorText(e)),
        })
      }
      onCancel={onClose}
    >
      <div className="br-set-bar">
        <Select
          style={{ minWidth: 260 }}
          value={kind}
          aria-label={t('settings.memo.paper')}
          onChange={(k) => change(() => setKind(k))}
          options={data.kinds.map((k) => ({ value: k, label: t(`memo.kind.${k}`) }))}
        />
        <Select
          style={{ minWidth: 140 }}
          value={digits}
          aria-label={t('settings.memo.format')}
          onChange={(d) => change(() => setDigits(d))}
          options={Object.keys(data.formats).map((d) => ({
            value: Number(d),
            label: t('settings.memo.digits', { n: localizeDigits(d, i18n.language) }),
          }))}
        />
      </div>
      <div className="br-memo-parts">
        {fields.map((f) => {
          const typed = parts[f.name] ?? '';
          const label = `${t(`settings.memo.part.${f.name}`)} (${localizeDigits(f.length, i18n.language)})`;
          return (
            <label key={f.name} className="br-set-field">
              <span>{label}</span>
              <Input
                inputMode="numeric"
                aria-label={t(`settings.memo.part.${f.name}`)}
                maxLength={f.length}
                status={typed && wrong(f) ? 'error' : undefined}
                value={typed}
                onChange={(e) => change(() => setParts({ ...parts, [f.name]: e.target.value }))}
              />
            </label>
          );
        })}
      </div>
      <label className="br-set-field">
        <span>{t('settings.memo.from')}</span>
        <DateField
          aria-label={t('settings.memo.from')}
          value={from}
          onChange={(day) => change(() => setFrom(day))}
        />
      </label>
      <label className="br-set-field">
        <span>{t('settings.enf.reason')}</span>
        <Input
          aria-label={t('settings.enf.reason')}
          maxLength={300}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
      </label>
      <Button disabled={!complete} loading={preview.isPending} onClick={() => preview.mutate(body)}>
        {t('settings.memo.preview')}
      </Button>
      {preview.data ? (
        <p role="status">
          {t('settings.memo.first')}: <b>{preview.data.preview_bn}</b>
        </p>
      ) : null}
      {preview.isError ? <p role="alert">{errorText(preview.error)}</p> : null}
    </Modal>
  );
}
