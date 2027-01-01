import { Button } from 'antd';
import { PageMessage } from '@/components/states';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';

export function Component() {
  const { t } = useTranslation();
  return (
    <PageMessage title={t('notFound.title')} text={t('notFound.text')}>
      <Link to="/">
        <Button type="primary">{t('notFound.back')}</Button>
      </Link>
    </PageMessage>
  );
}
