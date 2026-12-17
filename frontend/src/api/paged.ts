import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { apiFetch } from './client';
import { useActiveOrganizationId } from './organization';

/** The envelope of every paginated list (docs/API.md §1). */
export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface ListParams {
  page?: number;
  page_size?: number;
  search?: string;
  ordering?: string;
  [filter: string]: string | number | boolean | undefined;
}

const clean = (params: ListParams) =>
  Object.fromEntries(Object.entries(params).filter(([, v]) => v !== undefined && v !== ''));

/** A paginated list of the active organization; `key` names the resource, the organization is added automatically. */
export function usePagedList<T>(key: string, path: string, params: ListParams, enabled = true) {
  const org = useActiveOrganizationId();
  return useQuery({
    queryKey: [key, org, 'list', clean(params)],
    queryFn: ({ signal }) => apiFetch<Page<T>>(path, { query: clean(params), signal }),
    placeholderData: keepPreviousData,
    enabled,
    meta: { silent: true }, // the page shows its own error state with a retry button
  });
}

/** Every row of a (small) master list, e.g. roles for a dropdown. */
export function useAllRows<T>(key: string, path: string, params: ListParams = {}, enabled = true) {
  return usePagedList<T>(key, path, { page_size: 200, ...params }, enabled);
}
