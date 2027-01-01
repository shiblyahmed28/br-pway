import { Button, Skeleton } from 'antd';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import './ui/ui.css';

/** Shared loading, empty and error states: every page has all three (AGENTS.md). */
export function LoadingState() {
  const { t } = useTranslation();
  return (
    <div role="status" aria-live="polite" aria-label={t('loading')}>
      <Skeleton active paragraph={{ rows: 3 }} />
    </div>
  );
}

export function EmptyState({ title, text }: { title: string; text?: string }) {
  return (
    <div className="ui-state">
      <b>{title}</b>
      {text && <p>{text}</p>}
    </div>
  );
}

export function ErrorState({
  title,
  text,
  onRetry,
}: {
  title: string;
  text?: string;
  onRetry?: () => void;
}) {
  const { t } = useTranslation();
  return (
    <div className="ui-notice bad ui-state" role="alert">
      <b>{title}</b>
      {text && <p>{text}</p>}
      {onRetry && <Button onClick={onRetry}>{t('retry')}</Button>}
    </div>
  );
}

/** A page that could not be shown: not found, not allowed, broken. */
export function PageMessage({
  title,
  text,
  children,
}: {
  title: string;
  text: string;
  children: ReactNode;
}) {
  return (
    <section className="ui-sheet ui-page-message">
      <h1>{title}</h1>
      <p>{text}</p>
      <div>{children}</div>
    </section>
  );
}
