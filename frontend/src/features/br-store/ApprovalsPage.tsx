import { App as AntApp, Button, Input, Tabs } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import { useAnswer, useInbox, type InboxRow } from '@/api/brStock';
import { errorText } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS, registerBrStoreStrings } from './i18n';
import { WaitingDrawer } from './WaitingDrawer';
import './br-store.css';

registerBrStoreStrings();

/** One inbox for every BR document type waiting for the caller, with a tab per type and approve or reject. */
export default function ApprovalsPage() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const [params, setParams] = useSearchParams();
  const shown = params.get('id') ?? ''; // the messages and the dashboard open one document
  const show = (id: string) => setParams(id ? { id } : {}, { replace: true });
  const [type, setType] = useState('');
  const inbox = useInbox(type);
  const answer = useAnswer();
  const bn = i18n.language === 'bn';
  const counts = inbox.data?.counts ?? {};
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const names = new Map<string, string>();
  inbox.data?.results.forEach((r) => names.set(r.type, bn ? r.type_name_bn : r.type_name_en));
  const waited = (minutes: number) =>
    minutes >= 1440
      ? t('approvals.days', { n: localizeDigits(Math.floor(minutes / 1440), i18n.language) })
      : minutes >= 60
        ? t('approvals.hours', { n: localizeDigits(Math.floor(minutes / 60), i18n.language) })
        : t('approvals.minutes', { n: localizeDigits(minutes, i18n.language) });
  const [comment, setComment] = useState('');
  const act = async (row: InboxRow, action: 'APPROVE' | 'REJECT' | 'RETURN') => {
    try {
      await answer.mutateAsync({ id: row.id, action, comment });
      setComment('');
      show('');
      void message.success(t('approvals.done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <div className="br-page br-out">
      <h1>{t('approvals.title')}</h1>
      <p>{t('approvals.subtitle')}</p>
      <Tabs
        activeKey={type}
        onChange={setType}
        items={[
          { key: '', label: `${t('approvals.all')} (${localizeDigits(total, i18n.language)})` },
          ...Object.keys(counts).map((k) => ({
            key: k,
            label: `${names.get(k) ?? k} (${localizeDigits(counts[k] ?? 0, i18n.language)})`,
          })),
        ]}
      />
      <section className="br-out-card">
        <Input
          aria-label={t('approvals.comment')}
          placeholder={t('approvals.comment')}
          value={comment}
          maxLength={500}
          onChange={(e) => setComment(e.target.value)}
        />
        <table className="br-out-table">
          <thead>
            <tr>
              <th>{t('approvals.col.type')}</th>
              <th>{t('approvals.col.no')}</th>
              <th>{t('approvals.col.office')}</th>
              <th>{t('approvals.col.detail')}</th>
              <th>{t('approvals.col.why')}</th>
              <th>{t('approvals.col.waiting')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {inbox.data?.results.map((r) => (
              <tr key={r.id}>
                <td>{bn ? r.type_name_bn : r.type_name_en}</td>
                <td>{localizeDigits(r.number || '—', i18n.language)}</td>
                <td>{bn ? r.office_name_bn : r.office_name_en}</td>
                <td>{bn ? r.detail_bn : r.detail_en}</td>
                <td>
                  {t('approvals.why', {
                    step: localizeDigits(r.why.step, i18n.language),
                    of: localizeDigits(r.why.of, i18n.language),
                  })}
                </td>
                <td>{waited(r.waiting_minutes)}</td>
                <td className="br-out-actions">
                  <Button size="small" type="link" onClick={() => show(r.id)}>
                    {t('approvals.view')}
                  </Button>
                  <Button
                    size="small"
                    disabled={answer.isPending}
                    type="primary"
                    onClick={() => void act(r, 'APPROVE')}
                  >
                    {t('approvals.approve')}
                  </Button>
                  <Button
                    size="small"
                    disabled={answer.isPending}
                    onClick={() => void act(r, 'RETURN')}
                  >
                    {t('approvals.return')}
                  </Button>
                  <Button
                    size="small"
                    disabled={answer.isPending}
                    danger
                    onClick={() => void act(r, 'REJECT')}
                  >
                    {t('approvals.reject')}
                  </Button>
                </td>
              </tr>
            ))}
            {inbox.data && inbox.data.results.length === 0 && (
              <tr>
                <td colSpan={7}>{t('approvals.empty')}</td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
      {shown && (
        <WaitingDrawer
          id={shown}
          comment={comment}
          busy={answer.isPending}
          onComment={setComment}
          onAnswer={(row, action) => void act(row, action)}
          onClose={() => show('')}
        />
      )}
    </div>
  );
}
