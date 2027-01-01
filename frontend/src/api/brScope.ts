import { useQuery } from '@tanstack/react-query';
import { apiFetch } from './client';

/** Who the caller is in BR terms (docs/API.md, GET /br/me/scope/): roles with office, used for the header line. */
export interface MyScope {
  /** The dashboard of the person's highest role (null when they hold no BR role). */
  dashboard_type?: string | null;
  dashboard_types?: string[];
  roles: {
    code: string;
    name_bn: string;
    name_en: string;
    post: string;
    office: string;
    office_name_bn?: string;
    office_name_en?: string;
    dashboard_type?: string;
  }[];
  /** The first role's name, also for a role of no office (the administrator). */
  title?: { name_bn: string; name_en: string };
  /** The person behind the login, null without an employee record. */
  person?: { name_bn: string; name_en: string } | null;
  offices: { key: string; display_code: string; name_bn: string; name_en: string }[];
}

export const useMyScope = () =>
  useQuery({
    queryKey: ['br-me-scope'],
    queryFn: () => apiFetch<MyScope>('/api/v1/br/me/scope/'),
    meta: { silent: true },
    staleTime: 5 * 60_000,
  });
