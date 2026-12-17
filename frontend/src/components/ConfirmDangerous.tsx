import { Input, Modal } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

/** Type-to-confirm dialog for actions that are hard to undo (deactivate a user, reset a password, …). */
export function ConfirmDangerous(props: Props) {
  // Mounted only while open, so the typed text starts empty every time.
  return props.open ? <ConfirmDialog {...props} /> : null;
}

interface Props {
  open: boolean;
  title: string;
  text?: string;
  /** The word the user must type, e.g. the username. */
  confirmWord: string;
  okText?: string;
  loading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

function ConfirmDialog({
  open,
  title,
  text,
  confirmWord,
  okText,
  loading,
  onConfirm,
  onCancel,
}: Props) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState('');
  return (
    <Modal
      open={open}
      title={title}
      okText={okText ?? t('confirm')}
      cancelText={t('cancel')}
      okButtonProps={{ danger: true, disabled: typed.trim() !== confirmWord, loading }}
      onOk={onConfirm}
      onCancel={onCancel}
      destroyOnHidden
    >
      {text && <p>{text}</p>}
      <p>{t('confirmDangerous.prompt', { word: confirmWord })}</p>
      <Input
        value={typed}
        onChange={(e) => setTyped(e.target.value)}
        aria-label={t('confirmDangerous.prompt', { word: confirmWord })}
        autoComplete="off"
        onPressEnter={() => typed.trim() === confirmWord && onConfirm()}
      />
    </Modal>
  );
}
