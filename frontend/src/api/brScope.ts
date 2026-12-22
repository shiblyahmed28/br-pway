import { useQuery } from '@tanstack/react-query';
import { apiFetch } from './client';

/** Who the caller is in BR terms (docs/API.md, GET /br/me/scope/): roles with office, used for the header line. */
export interface MyScope {
  roles: { code: string; name_bn: string; name_en: string; post: string; office: string }[];
  offices: { key: string; display_code: string; name_bn: string; name_en: string }[];
}

export const useMyScope = () =>
  useQuery({
    queryKey: ['br-me-scope'],
    queryFn: () => apiFetch<MyScope>('/api/v1/br/me/scope/'),
    meta: { silent: true },
    staleTime: 5 * 60_000,
  });
