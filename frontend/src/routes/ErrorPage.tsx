import { Button } from 'antd';
import { PageMessage } from '@/components/states';
import { useTranslation } from 'react-i18next';
import { useRouteError } from 'react-router';

export function ErrorPage() {
  const { t } = useTranslation();
  const error = useRouteError();
  if (error) console.error(error);
  return (
    <div className="center-screen">
      <PageMessage title={t('error.title')} text={t('error.text')}>
        <Button onClick={() => window.location.reload()}>{t('retry')}</Button>
        <Button type="primary" href="/">
          {t('notFound.back')}
        </Button>
      </PageMessage>
    </div>
  );
}
