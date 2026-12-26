import { Alert, Button, Form, Input } from 'antd';
import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { confirmSetPassword, requestSetPassword } from '@/api/brComms';
import type { SetPasswordRequested } from '@/api/brComms';
import { ApiError, errorText } from '@/api/errors';
import { BR_COMMS_NS, registerBrCommsStrings } from './i18n';
import './br-comms.css';

registerBrCommsStrings();

/**
 * Choose a password (public page). Reached by the e-mailed link `/br/set-password/<token>` (the token names the
 * person) or with no token, when the person types their e-mail or mobile. Either way a code is sent first.
 * Mounted as a public route in `editions/index.ts` (UPSTREAM-002).
 */
export function SetPasswordPage({
  token = '',
  onSignIn,
}: {
  token?: string;
  onSignIn: () => void;
}) {
  const { t } = useTranslation(BR_COMMS_NS);
  const [step, setStep] = useState<SetPasswordRequested | null>(null);
  const [done, setDone] = useState(false);
  const request = useMutation({
    mutationFn: requestSetPassword,
    onSuccess: setStep,
  });
  const confirm = useMutation({
    mutationFn: confirmSetPassword,
    onSuccess: () => setDone(true),
  });

  const error = (e: unknown) =>
    e instanceof ApiError && e.code === 'otp_invalid' ? t('otp.invalid') : errorText(e);

  if (done)
    return (
      <div className="br-otp-page">
        <div className="br-otp-card">
          <h1>{t('setPassword.title')}</h1>
          <Alert type="success" showIcon message={t('setPassword.done')} />
          {confirm.data?.username && (
            <p>{t('setPassword.username', { name: confirm.data.username })}</p>
          )}
          <Button type="primary" onClick={onSignIn}>
            {t('setPassword.signIn')}
          </Button>
        </div>
      </div>
    );

  return (
    <div className="br-otp-page">
      <div className="br-otp-card">
        <h1>{t('setPassword.title')}</h1>
        {!step ? (
          <Form
            layout="vertical"
            onFinish={(v: { identity?: string }) =>
              request.mutate(token ? { token } : { identity: v.identity ?? '' })
            }
          >
            <p className="br-otp-note">
              {token ? t('setPassword.introToken') : t('setPassword.intro')}
            </p>
            {token ? null : (
              <Form.Item
                name="identity"
                label={t('setPassword.identity')}
                rules={[{ required: true }]}
              >
                <Input autoComplete="username" />
              </Form.Item>
            )}
            {request.error ? <p className="br-otp-error">{error(request.error)}</p> : null}
            <Button type="primary" htmlType="submit" loading={request.isPending} block>
              {t('setPassword.sendCode')}
            </Button>
          </Form>
        ) : (
          <Form
            layout="vertical"
            onFinish={(v: { code: string; password: string }) =>
              confirm.mutate({
                challenge_id: step.challenge_id,
                code: v.code,
                new_password: v.password,
              })
            }
          >
            <p className="br-otp-note">
              {t('setPassword.codeSent', { target: step.masked_target })}
            </p>
            <Form.Item name="code" label={t('setPassword.code')} rules={[{ required: true }]}>
              <Input inputMode="numeric" maxLength={6} autoComplete="one-time-code" />
            </Form.Item>
            <Form.Item
              name="password"
              label={t('setPassword.newPassword')}
              extra={t('setPassword.policy')}
              rules={[{ required: true }]}
            >
              <Input.Password autoComplete="new-password" />
            </Form.Item>
            <Form.Item
              name="again"
              label={t('setPassword.confirmPassword')}
              dependencies={['password']}
              rules={[
                { required: true },
                ({ getFieldValue }) => ({
                  validator: (_, value: string) =>
                    !value || value === getFieldValue('password')
                      ? Promise.resolve()
                      : Promise.reject(new Error(t('setPassword.mismatch'))),
                }),
              ]}
            >
              <Input.Password autoComplete="new-password" />
            </Form.Item>
            {confirm.error ? <p className="br-otp-error">{error(confirm.error)}</p> : null}
            <Button type="primary" htmlType="submit" loading={confirm.isPending} block>
              {t('setPassword.save')}
            </Button>
          </Form>
        )}
      </div>
    </div>
  );
}

export default SetPasswordPage;
