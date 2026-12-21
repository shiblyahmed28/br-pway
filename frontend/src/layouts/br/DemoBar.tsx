import { useTranslation } from 'react-i18next';
import { useBrConfig } from '@/api/brConfig';

/** Yellow demo strip, only when the server says BR_DEMO_MODE=true. The role switcher itself arrives with /br/me/scope/ (1.3). */
export function DemoBar() {
  const { t } = useTranslation('br-shell');
  const { data } = useBrConfig();
  if (!data?.demo_mode) return null;
  return (
    <div className="br-demobar" role="note" data-testid="demo-bar">
      <b>{t('demo.label')}</b>
      <span>{t('demo.note')}</span>
    </div>
  );
}
