import { useTranslation } from 'react-i18next';
import { useMe } from '@/api/me';
import { EmptyState, ErrorState, LoadingState } from '@/components/states';
import { PageHead } from '@/components/PageHead';

// FUTURE(8.2): KPI cards, trends and low-stock tables from the dashboard engine.
export function Component() {
  const { t } = useTranslation();
  const me = useMe();
  return (
    <>
      <PageHead title={t('dashboard.title')} note={t('dashboard.scopeNote')} />
      <div className="card">
        {me.isPending && <LoadingState />}
        {me.isError && (
          <ErrorState
            title={t('dashboard.errorTitle')}
            text={t('dashboard.errorText')}
            onRetry={() => void me.refetch()}
          />
        )}
        {me.isSuccess && (
          <>
            <h2>{t('dashboard.welcome', { name: me.data.display_name || me.data.username })}</h2>
            <p className="muted">{t('dashboard.signedInAs', { username: me.data.username })}</p>
            <EmptyState title={t('dashboard.emptyTitle')} text={t('dashboard.emptyText')} />
          </>
        )}
      </div>
    </>
  );
}
