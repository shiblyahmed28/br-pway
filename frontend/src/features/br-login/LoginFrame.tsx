import { Button, ConfigProvider } from 'antd';
import bnBD from 'antd/locale/bn_BD';
import enGB from 'antd/locale/en_GB';
import { useEffect, useMemo } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Navigate, useLocation } from 'react-router';
import { useAuth } from '@/auth/AuthProvider';
import { returnTo } from '@/auth/returnTo';
import { setLanguage } from '@/i18n';
import { BrLogo } from '@/layouts/br/BrLogo';
import { brAntdTheme } from '@/theme/br/antdTheme';
import '@/theme/br/fonts';
import { brCssVariables } from '@/theme/br/tokens';
import { BR_LOGIN_NS, registerBrLoginStrings } from './i18n';
import './br-login.css';

registerBrLoginStrings();

/** The page around every login step. Whoever is signed in goes on to the page they wanted. */
export function LoginFrame({ title, children }: { title: string; children: ReactNode }) {
  const { t, i18n } = useTranslation(BR_LOGIN_NS);
  const { status } = useAuth();
  const { search } = useLocation();
  const theme = useMemo(() => brAntdTheme(), []);
  const bangla = i18n.language === 'bn';
  useEffect(() => {
    document.title = `${title} | ${t('system')}`;
  }, [title, t]);
  if (status === 'authenticated') return <Navigate to={returnTo(search)} replace />;
  return (
    <ConfigProvider theme={theme} locale={bangla ? bnBD : enGB}>
      <main className="br-login-page" style={brCssVariables() as React.CSSProperties}>
        <div className="br-login-head">
          <BrLogo src="/br/br-logo.png" />
          <b>{t('system')}</b>
        </div>
        <section className="br-login-card">
          <h1>{title}</h1>
          {children}
        </section>
        <Button
          type="link"
          lang={bangla ? 'en' : 'bn'}
          onClick={() => setLanguage(bangla ? 'en' : 'bn')}
        >
          {t(bangla ? 'langEn' : 'langBn')}
        </Button>
      </main>
    </ConfigProvider>
  );
}
