import { Alert, App as AntApp, Button, Input, Modal, Space } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useApprovalActions } from '@/api/approvals';
import type { ActionKind, ApprovalRow } from '@/api/approvals';
import { errorText } from '@/api/errors';
import { useIdempotencyKey } from '@/api/idempotency';

type Answer = Exclude<ActionKind, 'DELEGATE'>;

/** Approve, return and reject, each confirmed with a comment (required for the last two). */
export function ApprovalActions({ approval, size }: { approval: ApprovalRow; size?: 'small' }) {
  const { t } = useTranslation('workflow');
  const [answer, setAnswer] = useState<Answer>();
  return (
    <Space wrap className="no-print">
      <Button type="primary" size={size} onClick={() => setAnswer('APPROVE')}>
        {t('act.APPROVE')}
      </Button>
      <Button size={size} onClick={() => setAnswer('RETURN')}>
        {t('act.RETURN')}
      </Button>
      <Button danger size={size} onClick={() => setAnswer('REJECT')}>
        {t('act.REJECT')}
      </Button>
      {answer && (
        <AnswerDialog approval={approval} answer={answer} onClose={() => setAnswer(undefined)} />
      )}
    </Space>
  );
}

function AnswerDialog({
  approval,
  answer,
  onClose,
}: {
  approval: ApprovalRow;
  answer: Answer;
  onClose: () => void;
}) {
  const { t } = useTranslation('workflow');
  const { message } = AntApp.useApp();
  const { act } = useApprovalActions();
  const idempotency = useIdempotencyKey();
  const [comment, setComment] = useState('');
  const [failure, setFailure] = useState<string>();
  const needed = answer !== 'APPROVE';

  const send = () => {
    setFailure(undefined);
    act.mutate(
      { id: approval.id, action: answer, comment: comment.trim(), key: idempotency.key() },
      {
        onSuccess: () => {
          void message.success(t(`done.${answer}`));
          onClose();
        },
        onError: (error) => {
          idempotency.renew();
          setFailure(errorText(error));
        },
      },
    );
  };

  return (
    <Modal
      open
      title={t(`confirm.${answer}`, { number: approval.document_number })}
      okText={t(`act.${answer}`)}
      okButtonProps={{ danger: answer === 'REJECT', disabled: needed && !comment.trim() }}
      cancelText={t('cancel', { ns: 'common' })}
      confirmLoading={act.isPending}
      onOk={send}
      onCancel={onClose}
    >
      {failure && <Alert type="error" showIcon title={failure} style={{ marginBottom: 12 }} />}
      <label htmlFor="approval-comment">{t(needed ? 'comment' : 'commentOptional')}</label>
      <Input.TextArea
        id="approval-comment"
        rows={3}
        maxLength={500}
        value={comment}
        onChange={(e) => {
          idempotency.renew();
          setComment(e.target.value);
        }}
      />
    </Modal>
  );
}
