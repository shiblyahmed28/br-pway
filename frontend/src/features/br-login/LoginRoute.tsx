import { useMutation } from '@tanstack/react-query';
import { Alert, Button, Form, Input } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useLocation } from 'react-router';
import { login } from '@/api/login';
import type { LoginNext } from '@/api/login';
import { useAuth } from '@/auth/AuthProvider';
import { LoginFrame } from './LoginFrame';
import { BR_LOGIN_NS } from './i18n';
import { CodeStep, Problem } from './steps';

/** `/login`: mobile number and password, then the code. */
export function Component() {
  const { t } = useTranslation(BR_LOGIN_NS);
  const { ended, check } = useAuth();
  const { search } = useLocation();
  const [step, setStep] = useState<LoginNext | null>(null);
  const go = (next: LoginNext) => {
    if (next.next === 'done') void check();
    else setStep(next);
  };
  const start = useMutation({
    mutationFn: (v: { mobile: string; password: string }) => login(v.mobile, v.password),
    onSuccess: go,
    meta: { silent: true },
  });
  const restart = () => {
    start.reset();
    setStep(null);
  };
  const required = [{ required: true, message: t('required') }];

  return (
    <LoginFrame title={t(step ? 'code.title' : 'login.title')}>
      {step ? (
        <CodeStep first={step} known onNext={go} onRestart={restart} />
      ) : (
        <Form
          layout="vertical"
          requiredMark={false}
          onFinish={(v: { mobile: string; password: string }) => start.mutate(v)}
        >
          {ended && !start.error ? (
            <Alert type="info" showIcon title={t('login.ended')} style={{ marginBottom: 16 }} />
          ) : null}
          <Form.Item name="mobile" label={t('login.mobile')} rules={required}>
            <Input type="tel" autoComplete="username" autoFocus />
          </Form.Item>
          <Form.Item name="password" label={t('login.password')} rules={required}>
            <Input.Password autoComplete="current-password" />
          </Form.Item>
          <Problem error={start.error} />
          <Button type="primary" htmlType="submit" block loading={start.isPending}>
            {t('login.go')}
          </Button>
          <div className="br-login-links">
            <Link to={{ pathname: '/login/first', search }}>{t('login.first')}</Link>
            <Link to={{ pathname: '/login/forgot', search }}>{t('login.forgot')}</Link>
          </div>
        </Form>
      )}
    </LoginFrame>
  );
}
