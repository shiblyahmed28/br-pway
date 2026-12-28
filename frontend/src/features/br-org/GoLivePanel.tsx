import { App as AntApp, Button, Popconfirm, Tag } from 'antd';
import { useTranslation } from 'react-i18next';
import { useGoLive, useReadiness } from '@/api/brActing';
import { errorText } from '@/api/errors';
import { BR_ORG_NS } from './i18n';

/** What a store in preparation still needs, and the button that opens it for stock work (Admin). */
export function GoLivePanel({ officeKey }: { officeKey: string }) {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const { message } = AntApp.useApp();
  const ready = useReadiness(officeKey, true);
  const goLive = useGoLive();
  const checks = ready.data?.checks ?? [];
  const missing = checks.some((c) => !c.ok);

  const start = async () => {
    try {
      await goLive.mutateAsync(officeKey);
      void message.success(t('live.done'));
    } catch (error) {
      void message.error(errorText(error));
    }
  };

  if (!ready.data) return null;
  return (
    <section aria-label={t('live.title')}>
      <div className="br-org-sep" />
      <h4>{t('live.title')}</h4>
      <ul className="br-org-checks">
        {checks.map((c) => (
          <li key={c.code}>
            <Tag color={c.ok ? 'blue' : 'orange'}>{t(c.ok ? 'live.ok' : 'live.missing')}</Tag>
            {i18n.language === 'bn' ? c.name_bn : c.name_en}
          </li>
        ))}
      </ul>
      <Popconfirm
        title={t('live.ask')}
        okText={t('live.go')}
        cancelText={t('form.cancel')}
        onConfirm={() => void start()}
        disabled={missing}
      >
        <Button type="primary" disabled={missing} loading={goLive.isPending}>
          {t('live.go')}
        </Button>
      </Popconfirm>
      {missing && <p className="br-org-sub">{t('live.hint')}</p>}
    </section>
  );
}
