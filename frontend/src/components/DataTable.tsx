import { Button, Checkbox, Dropdown, Table } from 'antd';
import type { TableColumnsType, TablePaginationConfig } from 'antd';
import type { SorterResult } from 'antd/es/table/interface';
import { useMemo, useState } from 'react';
import type { Key } from 'react';
import { useTranslation } from 'react-i18next';
import { EmptyState, ErrorState } from './states';

export interface TableState {
  page: number;
  pageSize: number;
  /** DRF ordering, e.g. `-name_en`; empty = server default. */
  ordering: string;
}

interface Props<T> {
  rowKey: (row: T) => string;
  columns: TableColumnsType<T>;
  rows: T[] | undefined;
  total: number;
  state: TableState;
  onChange: (next: TableState) => void;
  loading: boolean;
  error?: unknown;
  onRetry?: () => void;
  /** Shown when there are no rows. */
  emptyTitle: string;
  emptyText?: string;
  caption: string;
  /** Columns that start hidden (column chooser). */
  hiddenByDefault?: string[];
  onRowClick?: (row: T) => void;
}

/** Server-side paging and sorting, a column chooser, and the three states every list page needs. */
export function DataTable<T extends object>({
  rowKey,
  columns,
  rows,
  total,
  state,
  onChange,
  loading,
  error,
  onRetry,
  emptyTitle,
  emptyText,
  caption,
  hiddenByDefault = [],
  onRowClick,
}: Props<T>) {
  const { t } = useTranslation();
  const [hidden, setHidden] = useState<string[]>(hiddenByDefault);
  const keyOf = (c: { key?: Key; dataIndex?: unknown }) => String(c.key ?? c.dataIndex ?? '');
  const visible = useMemo(
    () => columns.filter((c) => !hidden.includes(keyOf(c))),
    [columns, hidden],
  );
  const sortField = state.ordering.replace(/^-/, '');
  const shown = useMemo(
    () =>
      visible.map((c) =>
        'sorter' in c && c.sorter
          ? {
              ...c,
              sortOrder:
                sortField === keyOf(c)
                  ? state.ordering.startsWith('-')
                    ? ('descend' as const)
                    : ('ascend' as const)
                  : null,
            }
          : c,
      ),
    [visible, sortField, state.ordering],
  );

  if (error && !rows) {
    return (
      <ErrorState title={t('table.errorTitle')} text={t('table.errorText')} onRetry={onRetry} />
    );
  }

  const handle = (
    pagination: TablePaginationConfig,
    _filters: unknown,
    sorter: SorterResult<T> | SorterResult<T>[],
  ) => {
    const s = Array.isArray(sorter) ? sorter[0] : sorter;
    const field = s?.order ? String(s.columnKey ?? s.field ?? '') : '';
    const ordering = field ? `${s?.order === 'descend' ? '-' : ''}${field}` : '';
    const sizeChanged = pagination.pageSize !== undefined && pagination.pageSize !== state.pageSize;
    onChange({
      page: sizeChanged || ordering !== state.ordering ? 1 : (pagination.current ?? 1),
      pageSize: pagination.pageSize ?? state.pageSize,
      ordering,
    });
  };

  return (
    <div className="data-table">
      <div className="data-table-tools">
        <Dropdown
          trigger={['click']}
          dropdownRender={() => (
            <div className="column-chooser" role="group" aria-label={t('table.columns')}>
              {columns.map((c) => (
                <div key={keyOf(c)}>
                  <Checkbox
                    checked={!hidden.includes(keyOf(c))}
                    onChange={(e) =>
                      setHidden((h) =>
                        e.target.checked ? h.filter((k) => k !== keyOf(c)) : [...h, keyOf(c)],
                      )
                    }
                  >
                    {c.title as string}
                  </Checkbox>
                </div>
              ))}
            </div>
          )}
        >
          <Button>{t('table.columns')}</Button>
        </Dropdown>
      </div>
      <Table<T>
        aria-label={caption}
        rowKey={rowKey}
        columns={shown}
        dataSource={rows ?? []}
        loading={{ spinning: loading, 'aria-label': t('loading') } as never}
        scroll={{ x: 'max-content' }}
        // no "nothing found" while the rows are still on their way
        locale={{
          emptyText: loading ? ' ' : <EmptyState title={emptyTitle} text={emptyText} />,
        }}
        pagination={{
          current: state.page,
          pageSize: state.pageSize,
          total,
          showSizeChanger: true,
          pageSizeOptions: [10, 25, 50, 100],
          showTotal: (n) => t('table.total', { count: n }),
        }}
        onChange={handle}
        onRow={
          onRowClick
            ? (row) => ({ onClick: () => onRowClick(row), style: { cursor: 'pointer' } })
            : undefined
        }
      />
      {error ? (
        <ErrorState title={t('table.errorTitle')} text={t('table.errorText')} onRetry={onRetry} />
      ) : null}
    </div>
  );
}

export const initialTable = (pageSize = 25): TableState => ({ page: 1, pageSize, ordering: '' });
