import { Button, Input, Modal } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { Codes, OtpAsk } from '@/api/brDirectOut';
import { BR_STORE_NS } from '../i18n';

interface Props {
  ask: OtpAsk;
  error: string;
  busy: boolean;
  onConfirm: (codes: Codes) => void;
  /** Closes the box; the paper stays in the list of open issues, for when the code comes later. */
  onLater: () => void;
  /** Gives the issue up. Left out: only closing is offered. */
  onCancel?: () => void;
}

/** The code step: one box of six digits for each person asked (the In-Charge of the store, the receiver or the issuer,
 *  as the setting says). */
export function OtpModal({ ask, error, busy, onConfirm, onLater, onCancel }: Props) {
  const { t } = useTranslation(BR_STORE_NS);
  const roles = Object.keys(ask.challenges ?? {});
  const [codes, setCodes] = useState<Record<string, string>>({});
  const complete = roles.every((r) => (codes[r] ?? '').length === 6);
  const submit = () =>
    onConfirm(
      Object.fromEntries(
        roles.map((r) => [
          r,
          { challenge_id: ask.challenges?.[r]?.challenge_id ?? '', code: codes[r] ?? '' },
        ]),
      ),
    );
  return (
    <Modal
      open
      footer={null}
      maskClosable={false}
      onCancel={onLater}
      title={t('out.otp.title')}
      destroyOnHidden
    >
      {roles.map((r) => (
        <div key={r} className="br-out-otp">
          <div className="br-out-hint">
            {t(`out.otp.sent.${r}`, { target: ask.challenges?.[r]?.masked_target ?? '' })}
          </div>
          <Input
            aria-label={t(`out.otp.code.${r}`)}
            autoFocus={r === roles[0]}
            inputMode="numeric"
            maxLength={6}
            className="br-out-otp-input"
            value={codes[r] ?? ''}
            onChange={(e) => setCodes({ ...codes, [r]: e.target.value.replace(/\D/g, '') })}
            onPressEnter={() => complete && submit()}
          />
        </div>
      ))}
      {error && (
        <div className="br-out-alert warn" role="alert">
          {error}
        </div>
      )}
      <div className="br-out-actions">
        {onCancel && (
          <Button danger onClick={onCancel}>
            {t('out.otp.cancel')}
          </Button>
        )}
        <Button onClick={onLater}>{t('out.otp.later')}</Button>
        <Button type="primary" disabled={!complete} loading={busy} onClick={submit}>
          {t('out.otp.confirm')}
        </Button>
      </div>
    </Modal>
  );
}
