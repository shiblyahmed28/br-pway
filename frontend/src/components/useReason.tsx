import { Input, Modal } from 'antd';
import { useState } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

interface Question {
  title: string;
  run: (reason: string) => void;
  cancelled?: () => void;
}

/** Asks for the reason of a change of a rule before it is saved (docs/WORKFLOW.md, "How settings behave").
 *  Put `prompt` in the page and call `ask(title, run)`; nothing is saved without a reason. */
export function useReason(): {
  ask: (title: string, run: Question['run'], cancelled?: () => void) => void;
  prompt: ReactNode;
} {
  const [question, setQuestion] = useState<Question | null>(null);
  return {
    ask: (title, run, cancelled) => setQuestion({ title, run, cancelled }),
    prompt: question ? <ReasonBox {...question} close={() => setQuestion(null)} /> : null,
  };
}

function ReasonBox({ title, run, cancelled, close }: Question & { close: () => void }) {
  const { t } = useTranslation();
  const [reason, setReason] = useState('');
  const text = reason.trim();
  return (
    <Modal
      open
      title={title}
      okText={t('save')}
      cancelText={t('cancel')}
      okButtonProps={{ disabled: !text }}
      onOk={() => {
        close();
        run(text);
      }}
      onCancel={() => {
        close();
        cancelled?.();
      }}
      destroyOnHidden
    >
      <p>{t('reasonPrompt.text')}</p>
      <Input.TextArea
        autoFocus
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        aria-label={t('reasonPrompt.label')}
        maxLength={300}
        autoSize={{ minRows: 2 }}
      />
    </Modal>
  );
}
