import { Alert, Button, Input } from 'antd';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { sendOtp, verifyOtp } from '@/api/brComms';
import { ApiError } from '@/api/errors';
import { localizeDigits } from '@/i18n/digits';
import { BR_COMMS_NS, registerBrCommsStrings } from './i18n';
import './br-comms.css';

registerBrCommsStrings();

const CHANNEL_KEY = { email: 'viaEmail', sms: 'viaSms', 'email+sms': 'viaBoth' } as const;

/** Seconds of a wait that is still left, counted down once a second from the moment the code was sent. */
function useCountdown(startedAt: number, seconds: number): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return Math.max(0, Math.ceil(seconds - (now - startedAt) / 1000));
}

function attemptsLeft(error: ApiError): number | null {
  const found = error.details.find((d) => d.field === 'attempts_left');
  return found ? Number(found.message) : null;
}

/** Step 2 of sign-in: the one-time code (docs/modules/br_comms.md). Shown when the API answers `otp_required`. */
export function OtpStep({
  onVerified,
  onSignOut,
}: {
  onVerified: () => void;
  onSignOut: () => void;
}) {
  const { t, i18n } = useTranslation(BR_COMMS_NS);
  const [code, setCode] = useState('');
  // The query sends the code once per visit (React runs effects twice in development; a query is shared).
  const sent = useQuery({
    queryKey: ['br-comms', 'otp-login'],
    queryFn: () => sendOtp('LOGIN'),
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
    meta: { silent: true },
  });
  const verify = useMutation({
    mutationFn: (value: string) => verifyOtp(sent.data?.challenge_id ?? '', value),
    onSuccess: onVerified,
    // a wrong code is cleared so the next one can be typed at once (the boxes were left full)
    onError: () => setCode(''),
    meta: { silent: true },
  });
  const wait = useCountdown(sent.dataUpdatedAt, sent.data?.resend_after ?? 0);

  const sendError = sent.error instanceof ApiError ? sent.error : null;
  const verifyError = verify.error instanceof ApiError ? verify.error : null;
  const locked = sendError?.code === 'otp_locked' || verifyError?.code === 'otp_locked';

  const problem = (() => {
    if (sendError) {
      const key: Record<string, string> = {
        otp_no_target: 'noTarget',
        otp_rate_limited: 'tooMany',
        otp_cooldown: 'tooMany',
      };
      const known = key[sendError.code];
      return known ? t(`otp.${known}`) : t('otp.failed');
    }
    if (!verifyError) return null;
    if (verifyError.code === 'otp_expired') return t('otp.expired');
    const left = attemptsLeft(verifyError);
    return left === null
      ? t('otp.invalid')
      : t('otp.attemptsLeft', { n: localizeDigits(left, i18n.language) });
  })();

  const submit = (value: string) => {
    if (value.length === 6 && sent.data && !verify.isPending) verify.mutate(value);
  };

  return (
    <div className="br-otp-page">
      <div className="br-otp-card">
        <h1>{t('otp.title')}</h1>
        {sent.isFetching && !sent.data ? <p className="br-otp-note">{t('otp.sending')}</p> : null}
        {sent.data ? (
          <p className="br-otp-note">
            {t('otp.sentTo', { target: sent.data.masked_target })}{' '}
            {t(`otp.${CHANNEL_KEY[sent.data.channel]}`)}
          </p>
        ) : null}
        {locked ? <Alert type="error" showIcon message={t('otp.locked')} /> : null}
        {!locked && problem ? <p className="br-otp-error">{problem}</p> : null}
        {!locked && sent.data ? (
          <>
            <div className="br-otp-boxes">
              <Input.OTP
                length={6}
                inputMode="numeric"
                aria-label={t('otp.codeLabel')}
                value={code}
                onChange={(value) => {
                  setCode(value);
                  submit(value);
                }}
                disabled={verify.isPending}
              />
            </div>
            <Button
              type="primary"
              block
              loading={verify.isPending}
              disabled={code.length !== 6}
              onClick={() => submit(code)}
            >
              {t('otp.verify')}
            </Button>
          </>
        ) : null}
        <div className="br-otp-actions">
          <Button
            disabled={wait > 0 || sent.isFetching || locked}
            onClick={() => {
              setCode('');
              verify.reset();
              void sent.refetch();
            }}
          >
            {t('otp.resend')}
          </Button>
          <Button type="link" onClick={onSignOut}>
            {t('otp.signOut')}
          </Button>
        </div>
        {wait > 0 ? (
          <p className="br-otp-timer">
            {t('otp.resendIn', { seconds: localizeDigits(wait, i18n.language) })}
          </p>
        ) : null}
      </div>
    </div>
  );
}

export default OtpStep;
