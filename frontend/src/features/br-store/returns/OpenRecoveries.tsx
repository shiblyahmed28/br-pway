import { App as AntApp, Button, Input, Modal } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useCloseRecovery, useInLookup, type RecoveryIssue } from '@/api/brStockIn';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';

/** Issues whose old material has not all come back. The Store In-Charge may stop waiting for one, with a reason. */
export function OpenRecoveries({ office }: { office: string }) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const can = useCan();
  const lookup = useInLookup(office);
  const close = useCloseRecovery();
  const [issue, setIssue] = useState<RecoveryIssue>();
  const [reason, setReason] = useState('');
  const issues = lookup.data?.issues ?? [];
  if (!can('br.store.approve') || issues.length === 0) return null;
  const num = (v: string | null) => localizeDigits(Number(v ?? 0), i18n.language);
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
      <p className="br-out-hint">{t('ret.rec.openHint')}</p>
      <table className="br-out-table">
        <thead>
          <tr>
            <th>{t('ret.rec.issue')}</th>
            <th>{t('ret.rec.receiver')}</th>
            <th className="num">{t('ret.rec.expected')}</th>
            <th className="num">{t('ret.rec.back')}</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {issues.map((i) => (
            <tr key={i.id}>
              <td>{localizeDigits(i.challan_no, i18n.language)}</td>
              <td>{i18n.language === 'bn' ? i.receiver_name_bn : i.receiver_name_en}</td>
              <td className="num">{num(i.expected)}</td>
              <td className="num">{num(i.received)}</td>
              <td>
                <Button type="link" onClick={() => setIssue(i)}>
                  {t('ret.rec.close')}
                </Button>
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
