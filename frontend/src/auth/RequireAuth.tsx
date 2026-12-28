import { Alert, Button, Spin } from 'antd';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Navigate, useLocation } from 'react-router';
import { useAuth } from './AuthProvider';
import { loginPath } from './returnTo';

/** Route guard: a signed-out visitor gets the login page and comes back to the page they asked for. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { status, check } = useAuth();
  const location = useLocation();
  const { t } = useTranslation();

  if (status === 'authenticated') return <>{children}</>;
  if (status === 'unauthenticated')
    return <Navigate to={loginPath(location.pathname + location.search)} replace />;
  if (status === 'error') {
    return (
      <div className="center-screen">
        <Alert
          type="error"
          showIcon
          title={t('auth.failedTitle')}
          description={t('auth.failedText')}
          action={<Button onClick={() => void check()}>{t('auth.signInAgain')}</Button>}
        />
      </div>
    );
  }
  return (
    <div className="center-screen" role="status" aria-live="polite">
      <Spin size="large" />
      <p className="muted">{t('loading')}</p>
    </div>
  );
}
