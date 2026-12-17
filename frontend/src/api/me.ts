import { useQuery } from '@tanstack/react-query';
import { apiFetch } from './client';

export interface MeOrganization {
  id: string;
  code: string;
  name_en: string;
  name_bn: string;
  brand_color: string;
  is_default: boolean;
}

export interface Me {
  id: string;
  username: string;
  email: string;
  display_name: string;
  is_active: boolean;
  is_super_admin: boolean;
  last_login_at: string | null;
  organizations: MeOrganization[];
  permissions: unknown[];
}

export const fetchMe = () => apiFetch<Me>('/api/v1/me/');

/** The signed-in user's own record. Pages show their own error state, so no global toast. */
export function useMe() {
  return useQuery({ queryKey: ['me'], queryFn: fetchMe, meta: { silent: true } });
}
