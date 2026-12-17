import { Button, Input } from 'antd';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

/** Search box + page-specific filters + reset, wrapping on small screens. */
export function FilterBar({
  search,
  onSearch,
  onReset,
  children,
  searchLabel,
}: {
  search: string;
  onSearch: (value: string) => void;
  onReset: () => void;
  children?: ReactNode;
  searchLabel?: string;
}) {
  const { t } = useTranslation();
  return (
    <div className="filter-bar" role="search">
      <Input.Search
        allowClear
        defaultValue={search}
        key={search === '' ? 'empty' : 'set'}
        placeholder={searchLabel ?? t('table.search')}
        aria-label={searchLabel ?? t('table.search')}
        onSearch={onSearch}
        style={{ maxWidth: 320 }}
      />
      {children}
      <Button onClick={onReset}>{t('table.resetFilters')}</Button>
    </div>
  );
}
