import { useEffect } from 'react';
import { Link, Navigate } from 'react-router';
import { useAuth } from '@/auth/AuthProvider';
import { setLanguage } from '@/i18n';
import { BrLogo } from '@/layouts/br/BrLogo';
import { registerBrShellStrings } from '@/layouts/br/i18n';
import { usePhoneApp } from '@/layouts/br/phoneApp';
import { brCssVariables } from '@/theme/br/tokens';
import '@/theme/br/fonts';
import { registerBrMobileStrings } from './i18n';
import { useWords } from './words';
import './br-mobile.css';

registerBrMobileStrings();
registerBrShellStrings();

/** Screen 1, public: the front door of the phone app. The password itself is typed on the sign-in page (Keycloak). */
export function Component() {
  const { t, lang } = useWords();
  const { status, signIn } = useAuth();
  usePhoneApp();
  useEffect(() => {
    document.title = t('appName');
  }, [t]);
  if (status === 'authenticated') return <Navigate to="/m" replace />;
  return (
    <main className="br-m br-m-start" style={brCssVariables() as React.CSSProperties}>
      <BrLogo src="/br/br-logo.png" />
      <h1>{t('start.railway')}</h1>
      <p>{t('start.system')}</p>
      <button type="button" className="br-m-btn" onClick={() => void signIn('/m')}>
        {t('start.signIn')}
      </button>
      <Link to="/br/set-password" className="br-m-btn out">
        {t('start.setPassword')}
      </Link>
      <p className="br-m-hint">{t('start.hint')}</p>
      <button
        type="button"
        className="br-m-link"
        onClick={() => setLanguage(lang === 'bn' ? 'en' : 'bn')}
      >
        {t(lang === 'bn' ? 'langEn' : 'langBn')}
      </button>
    </main>
  );
}
