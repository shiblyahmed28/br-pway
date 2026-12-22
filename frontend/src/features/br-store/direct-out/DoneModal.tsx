import { Button, Modal } from 'antd';
import { useTranslation } from 'react-i18next';
import { printIssueChallan } from '@/api/brDirectOut';
import { localizeDigits } from '@/i18n/digits';
import { BR_STORE_NS } from '../i18n';

interface Props {
  id: string;
  challan: string;
  waiting: 'incharge' | 'tier' | null;
  split: boolean;
  onDone: () => void;
}

/** The end: the challan number (or where the document went), a print button and Done. */
export function DoneModal({ id, challan, waiting, split, onDone }: Props) {
  const { t, i18n } = useTranslation(BR_STORE_NS);
  return (
    <Modal
      open
      footer={null}
      closable={false}
      title={waiting ? t('out.done.sentTitle') : t('out.done.title')}
    >
      {challan && (
        <p>
          {t('out.done.challan')}{' '}
          <b data-testid="challan-no">{localizeDigits(challan, i18n.language)}</b>
        </p>
      )}
      {waiting && <p>{t(`out.done.waiting.${waiting}`)}</p>}
      {split && <p>{t('out.done.split')}</p>}
      <div className="br-out-actions">
        {challan && (
          <Button onClick={() => void printIssueChallan(id, challan)}>{t('out.done.print')}</Button>
        )}
        <Button type="primary" onClick={onDone}>
          {t('out.done.done')}
        </Button>
      </div>
    </Modal>
  );
}
