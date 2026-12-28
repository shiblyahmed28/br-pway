import { useMutation } from '@tanstack/react-query';
import { Button, Form, Input } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useLocation } from 'react-router';
import { askCode } from '@/api/login';
import type { LoginNext } from '@/api/login';
import { useAuth } from '@/auth/AuthProvider';
import { LoginFrame } from './LoginFrame';
import { BR_LOGIN_NS } from './i18n';
import { CodeStep, PasswordStep, Problem } from './steps';

/** First login and forgotten password: the number, the code, a new password; then the person is signed in. */
export function NumberFlow({ flow }: { flow: 'FIRST_LOGIN' | 'RESET' }) {
  const { t } = useTranslation(BR_LOGIN_NS);
  const { check } = useAuth();
  const { search } = useLocation();
  const [step, setStep] = useState<LoginNext | null>(null);
  const words = flow === 'FIRST_LOGIN' ? 'first' : 'forgot';
  const go = (next: LoginNext) => {
    if (next.next === 'done') void check();
    else setStep(next);
  };
  const ask = useMutation({
    mutationFn: (mobile: string) => askCode(mobile, flow),
    onSuccess: go,
    meta: { silent: true },
  });
  const restart = () => {
    ask.reset();
    setStep(null);
  };
  const title =
    step?.next === 'code'
      ? 'code.title'
      : step?.next === 'password'
        ? 'new.title'
        : `${words}.title`;

  return (
    <LoginFrame title={t(title)}>
      {step?.next === 'code' ? (
        <CodeStep first={step} known={false} onNext={go} onRestart={restart} />
      ) : step?.next === 'password' ? (
        <PasswordStep ticket={step.ticket ?? ''} onNext={go} onRestart={restart} />
      ) : (
        <Form
          layout="vertical"
          requiredMark={false}
          onFinish={(v: { mobile: string }) => ask.mutate(v.mobile)}
        >
          <p>{t(`${words}.intro`)}</p>
          <Form.Item
            name="mobile"
            label={t('login.mobile')}
            rules={[{ required: true, message: t('required') }]}
          >
            <Input type="tel" autoComplete="username" autoFocus />
          </Form.Item>
          <Problem error={ask.error} />
          <Button type="primary" htmlType="submit" block loading={ask.isPending}>
            {t('sendCode')}
          </Button>
          <div className="br-login-links">
            <Link to={{ pathname: '/login', search }}>{t('back')}</Link>
          </div>
        </Form>
      )}
    </LoginFrame>
  );
}
