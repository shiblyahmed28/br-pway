import { useMutation } from '@tanstack/react-query';
import { Alert, Button, Checkbox, Form, Input } from 'antd';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ApiError, errorText } from '@/api/errors';
import { confirmCode, resendCode, setPassword } from '@/api/login';
import type { LoginNext } from '@/api/login';
import { localizeDigits } from '@/i18n/digits';
import { BR_LOGIN_NS, registerBrLoginStrings } from './i18n';

registerBrLoginStrings();

export const Problem = ({ error }: { error: unknown }) =>
  error ? (
    <p className="br-login-error" role="alert">
      {errorText(error)}
    </p>
  ) : null;

function useSecondsLeft(until: number): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return Math.max(0, Math.ceil((until - now) / 1000));
}

const waitUntil = (step: LoginNext) => Date.now() + (step.resend_after ?? 0) * 1000;

/** The 6-digit code. `known`: the password was right, so the page may say whether the message went out. */
export function CodeStep({
  first,
  known,
  onNext,
  onRestart,
}: {
  first: LoginNext;
  known: boolean;
  onNext: (next: LoginNext) => void;
  onRestart: () => void;
}) {
  const { t, i18n } = useTranslation(BR_LOGIN_NS);
  const [step, setStep] = useState(first);
  const [until, setUntil] = useState(() => waitUntil(first));
  const [code, setCode] = useState('');
  const [remember, setRemember] = useState(false);
  const wait = useSecondsLeft(until);
  const ticket = first.ticket ?? '';
  const confirm = useMutation({
    mutationFn: (value: string) => confirmCode(ticket, value, remember),
    onSuccess: onNext,
    onError: () => setCode(''), // the next one can be typed at once
    meta: { silent: true },
  });
  const again = useMutation({
    mutationFn: (byEmail: boolean) => resendCode(ticket, byEmail),
    onSuccess: (next) => {
      confirm.reset();
      setCode('');
      setStep({ ...next, masked_target: next.masked_target || step.masked_target });
      setUntil(waitUntil(next));
    },
    meta: { silent: true },
  });
  const submit = (value: string) => {
    if (value.length === 6 && !confirm.isPending) confirm.mutate(value);
  };
  const error = again.error ?? confirm.error;
  const over = error instanceof ApiError && error.code === 'login_restart';
  const target = step.masked_target ?? '';
  const failed = known && !step.sent && !step.resend_after;

  if (over)
    return (
      <>
        <Problem error={error} />
        <Button type="primary" block onClick={onRestart}>
          {t('back')}
        </Button>
      </>
    );
  return (
    <>
      {failed ? (
        <Alert type="error" showIcon title={t('code.failed')} />
      ) : (
        <p>{step.sent ? t(known ? 'code.sent' : 'code.maybe', { target }) : t('code.wait')}</p>
      )}
      <Problem error={error} />
      {/* no code belongs to this login yet: one typed now would count as a wrong try (BUG-215) */}
      {step.sent && (
        <>
          <div className="br-login-boxes">
            <Input.OTP
              length={6}
              inputMode="numeric"
              autoComplete="one-time-code"
              aria-label={t('code.label')}
              value={code}
              disabled={confirm.isPending}
              onChange={(value) => {
                setCode(value);
                submit(value);
              }}
            />
          </div>
          {first.can_remember ? (
            <p>
              <Checkbox checked={remember} onChange={(e) => setRemember(e.target.checked)}>
                {t('code.remember')}
              </Checkbox>
            </p>
          ) : null}
          <Button
            type="primary"
            block
            loading={confirm.isPending}
            disabled={code.length !== 6}
            onClick={() => submit(code)}
          >
            {t('code.go')}
          </Button>
        </>
      )}
      <div className="br-login-links">
        <Button disabled={wait > 0 || again.isPending} onClick={() => again.mutate(false)}>
          {t('code.again')}
        </Button>
        <Button disabled={wait > 0 || again.isPending} onClick={() => again.mutate(true)}>
          {t('code.email')}
        </Button>
        <Button type="link" onClick={onRestart}>
          {t('back')}
        </Button>
      </div>
      {wait > 0 ? (
        <p>{t('code.againIn', { seconds: localizeDigits(wait, i18n.language) })}</p>
      ) : null}
    </>
  );
}

/** The last step of the first login and of a forgotten password. */
export function PasswordStep({
  ticket,
  onNext,
  onRestart,
}: {
  ticket: string;
  onNext: (next: LoginNext) => void;
  onRestart: () => void;
}) {
  const { t } = useTranslation(BR_LOGIN_NS);
  const save = useMutation({
    mutationFn: (password: string) => setPassword(ticket, password),
    onSuccess: onNext,
    meta: { silent: true },
  });
  const required = { required: true, message: t('required') };
  return (
    <Form
      layout="vertical"
      requiredMark={false}
      onFinish={(v: { password: string }) => save.mutate(v.password)}
    >
      <Form.Item name="password" label={t('new.password')} extra={t('new.rule')} rules={[required]}>
        <Input.Password autoComplete="new-password" autoFocus />
      </Form.Item>
      <Form.Item
        name="again"
        label={t('new.again')}
        dependencies={['password']}
        rules={[
          required,
          ({ getFieldValue }) => ({
            validator: (_, value: string) =>
              !value || value === getFieldValue('password')
                ? Promise.resolve()
                : Promise.reject(new Error(t('new.mismatch'))),
          }),
        ]}
      >
        <Input.Password autoComplete="new-password" />
      </Form.Item>
      <Problem error={save.error} />
      <Button type="primary" htmlType="submit" block loading={save.isPending}>
        {t('new.go')}
      </Button>
      <div className="br-login-links">
        <Button type="link" onClick={onRestart}>
          {t('back')}
        </Button>
      </div>
    </Form>
  );
}
