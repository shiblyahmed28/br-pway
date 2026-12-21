import { App as AntApp, Radio } from 'antd';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { saveOtpPreference, useOtpPreference } from '@/api/brComms';
import { errorText } from '@/api/errors';
import { LoadingState } from '@/components/states';
import { BR_COMMS_NS, registerBrCommsStrings } from './i18n';
import './br-comms.css';

registerBrCommsStrings();

const MODE_KEY = { email: 'modeEmail', sms: 'modeSms', both: 'modeBoth' } as const;

/** Profile: where this person's sign-in code goes. They choose only when the administrator set `user_choice`. */
export default function OtpPreferencePage() {
  const { t } = useTranslation(BR_COMMS_NS);
  const { message } = AntApp.useApp();
  const client = useQueryClient();
  const pref = useOtpPreference();
  const save = useMutation({
    mutationFn: saveOtpPreference,
    onSuccess: (next) => {
      client.setQueryData(['br-comms', 'otp-preference'], next);
      void message.success(t('preference.saved'));
    },
    onError: (error) => void message.error(errorText(error)),
  });
  if (pref.isLoading || !pref.data) return <LoadingState />;
  const data = pref.data;
  return (
    <div className="br-page">
      <h1>{t('preference.title')}</h1>
      {data.can_choose ? (
        <Radio.Group
          value={data.channel}
          onChange={(e) => save.mutate(e.target.value as 'email' | 'sms')}
          disabled={save.isPending}
        >
          <Radio value="email" disabled={!data.has_email}>
            {t('preference.email')}
            {data.has_email ? '' : ` (${t('preference.noEmail')})`}
          </Radio>
          <Radio value="sms" disabled={!data.has_mobile}>
            {t('preference.sms')}
            {data.has_mobile ? '' : ` (${t('preference.noMobile')})`}
          </Radio>
        </Radio.Group>
      ) : (
        <p>
          {t('preference.fixed', {
            mode: t(`preference.${MODE_KEY[data.mode as keyof typeof MODE_KEY] ?? 'modeEmail'}`),
          })}
        </p>
      )}
    </div>
  );
}
