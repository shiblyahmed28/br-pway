import { App as AntApp, Button, Input, Modal } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useAskReversal, type PaperReversal, type ReversalKind } from '@/api/brReversal';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';

interface Props {
  kind: ReversalKind;
  paper: string;
  /** What people call the paper; said to a screen reader and in the question. */
  number: string;
  /** The newest request about this paper, where the list knows it. */
  reversal?: PaperReversal | null;
}

/** On a posted paper: ask the AEN/SAEN to undo it. While a request is open, or once it is done, says so instead. */
export function ReversalButton({ kind, paper, number, reversal }: Props) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  const { message } = AntApp.useApp();
  const can = useCan();
  const ask = useAskReversal();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const shown = localizeDigits(number, i18n.language);
  if (reversal?.stage === 'DONE')
    return <span>{t('rev.by', { no: localizeDigits(reversal.number, i18n.language) })}</span>;
  if (reversal?.stage === 'WAITING' || reversal?.stage === 'SENT_BACK')
    return <span>{t(`rev.asked.${reversal.stage}`)}</span>;
  if (!can('br.reversal.ask')) return null;
  const send = async () => {
    try {
      await ask.mutateAsync({ kind, paper, reason: reason.trim() });
      setOpen(false);
      setReason('');
      void message.success(t('rev.sent'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };
  return (
    <>
      <Button size="small" aria-label={`${t('rev.ask')} ${shown}`} onClick={() => setOpen(true)}>
        {t('rev.ask')}
      </Button>
      <Modal
        open={open}
        title={t('rev.title', { no: shown })}
        okText={t('rev.send')}
        cancelText={t('rev.back')}
        okButtonProps={{ disabled: !reason.trim(), loading: ask.isPending }}
        onOk={() => void send()}
        onCancel={() => setOpen(false)}
      >
        <p>{t('rev.hint')}</p>
        <Input.TextArea
          aria-label={t('rev.reason')}
          placeholder={t('rev.reason')}
          value={reason}
          maxLength={300}
          rows={3}
          onChange={(e) => setReason(e.target.value)}
        />
      </Modal>
    </>
  );
}
