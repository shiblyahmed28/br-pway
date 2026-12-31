import { App as AntApp, Button, Input, Modal } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useCloseRecovery, useInLookup, type RecoveryIssue } from '@/api/brStockIn';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';

/** Issues whose old material has not all come back: what was given, what came back unused, as S/H and as U/S, and what
 *  is open. The Store In-Charge may stop waiting for one, with a reason. */
export function OpenRecoveries({ office }: { office: string }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const can = useCan();
  const lookup = useInLookup(office);
  const close = useCloseRecovery();
  const [issue, setIssue] = useState<RecoveryIssue>();
  const [reason, setReason] = useState('');
  const issues = lookup.data?.issues ?? [];
  if (issues.length === 0) return null;
  const mayClose = can('br.store.approve');
  const bn = i18n.language === 'bn';
  const num = (v: string | null) => (v === null ? '—' : localizeDigits(Number(v), i18n.language));
  const submit = async () => {
    if (!issue) return;
    try {
      await close.mutateAsync({ id: issue.id, reason: reason.trim() });
      setIssue(undefined);
      setReason('');
      void message.success(t('ret.rec.closed'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <section className="br-out-card">
      <h2>{t('ret.rec.openTitle')}</h2>
      {mayClose && <p className="br-out-hint">{t('ret.rec.openHint')}</p>}
      <table className="br-out-table">
        <thead>
          <tr>
            <th>{t('ret.rec.issue')}</th>
            <th>{t('ret.rec.receiver')}</th>
            <th>{t('ret.rec.item')}</th>
            <th className="num">{t('ret.rec.given')}</th>
            <th className="num">{t('ret.rec.expected')}</th>
            <th className="num">{t('ret.rec.unused')}</th>
            <th className="num">{t('ret.rec.sh')}</th>
            <th className="num">{t('ret.rec.us')}</th>
            <th className="num">{t('ret.rec.left')}</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {issues.map((i) => (
            <tr key={i.id}>
              <td>{localizeDigits(i.challan_no, i18n.language)}</td>
              <td>
                {bn ? i.receiver_name_bn : i.receiver_name_en}
                {i.gang && (
                  <div className="br-out-hint">
                    {t('ret.rec.gang', { no: localizeDigits(i.gang, i18n.language) })}
                  </div>
                )}
              </td>
              <td>
                {i.lines.map((l) => (
                  <div key={l.item_code}>{bn ? l.item_name_bn : l.item_name_en}</div>
                ))}
              </td>
              <td className="num">{num(i.issued)}</td>
              <td className="num">{num(i.expected ?? i.issued)}</td>
              <td className="num">{num(i.unused)}</td>
              <td className="num">{num(i.sh)}</td>
              <td className="num">{num(i.us)}</td>
              <td className="num">
                <b>{num(i.open)}</b>
              </td>
              <td>
                {mayClose && (
                  <Button type="link" onClick={() => setIssue(i)}>
                    {t('ret.rec.close')}
                  </Button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <Modal
        open={Boolean(issue)}
        title={t('ret.rec.close')}
        okText={t('ret.rec.close')}
        cancelText={t('in.batch.cancel')}
        okButtonProps={{ disabled: !reason.trim(), loading: close.isPending }}
        onCancel={() => setIssue(undefined)}
        onOk={() => void submit()}
      >
        <label className="br-out-field">
          <span>{t('ret.rec.closeReason')}</span>
          <Input
            aria-label={t('ret.rec.closeReason')}
            maxLength={200}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </label>
      </Modal>
    </section>
  );
}
