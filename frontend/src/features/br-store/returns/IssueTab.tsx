import { App as AntApp, Button, Input, Select } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useDirectOut, usePostedIssues, useReturnToIssue } from '@/api/brDirectOut';
import { errorText } from '@/api/errors';
import { BR_STORE_NS } from '../i18n';
import { ReturnRows } from './ReturnRows';
import { ReversalButton } from './ReversalButton';

const GRADES = ['NEW', 'SH', 'US'];

/** Returns: unused material back from a direct stock out, named by its challan (D-BR-054). */
export function IssueTab() {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const list = usePostedIssues();
  const [id, setId] = useState<string | undefined>();
  const [item, setItem] = useState<string | undefined>();
  const [qty, setQty] = useState('');
  const [grade, setGrade] = useState('NEW');
  const [reason, setReason] = useState('');
  const doc = useDirectOut(id);
  const send = useReturnToIssue();
  const bn = i18n.language === 'bn';
  const items = [...new Map((doc.data?.lines ?? []).map((l) => [l.item, l])).values()];
  const chosen = list.data?.results.find((r) => r.id === id);
  const submit = async () => {
    if (!id || !item) return;
    try {
      await send.mutateAsync({ id, item, qty, grade, reason });
      setQty('');
      setReason('');
      void message.success(t('ret.done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <section className="br-out-card">
      <h2>{t('ret.issue.title')}</h2>
      {list.data?.results.length === 0 && <p>{t('ret.none')}</p>}
      <div className="br-out-grid">
        <label className="br-out-field">
          <span>{t('ret.issue.challan')}</span>
          <Select
            aria-label={t('ret.issue.challan')}
            value={id}
            onChange={(v) => {
              setId(v);
              setItem(undefined);
            }}
            options={list.data?.results.map((r) => ({
              value: r.id,
              label: `${r.challan_no} · ${bn ? r.receiver_name_bn : r.receiver_name_en}`,
            }))}
          />
        </label>
        <label className="br-out-field">
          <span>{t('ret.line')}</span>
          <Select
            aria-label={t('ret.line')}
            value={item}
            disabled={!id}
            onChange={setItem}
            options={items.map((l) => ({ value: l.item, label: l.item_code }))}
          />
        </label>
        <label className="br-out-field">
          <span>{t('ret.qty')}</span>
          <Input aria-label={t('ret.qty')} value={qty} onChange={(e) => setQty(e.target.value)} />
        </label>
        <label className="br-out-field">
          <span>{t('ret.grade')}</span>
          <Select
            aria-label={t('ret.grade')}
            value={grade}
            onChange={setGrade}
            options={GRADES.map((g) => ({ value: g, label: t(`out.grade.${g}`) }))}
          />
        </label>
        <label className="br-out-field grow">
          <span>{t('ret.reason')}</span>
          <Input
            aria-label={t('ret.reason')}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </label>
      </div>
      <div className="br-out-actions">
        <Button
          type="primary"
          disabled={!item || !qty}
          loading={send.isPending}
          onClick={() => void submit()}
        >
          {t('ret.submit')}
        </Button>
        {chosen && (
          <ReversalButton
            kind="direct_out"
            paper={chosen.id}
            number={chosen.challan_no}
            reversal={chosen.reversal}
          />
        )}
      </div>
      <ReturnRows rows={doc.data?.returns ?? []} />
    </section>
  );
}
