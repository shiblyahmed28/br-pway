import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';

/** Typed client for the BR office, role and HRM endpoints (docs/API.md, prompts 1.3 and 1.4). */
export type OfficeStatus = 'ACTIVE' | 'PROPOSED' | 'PILOTED' | 'INACTIVE';

export interface OfficeNode {
  key: string;
  display_code: string;
  level: string;
  level_rank: number;
  level_name_bn: string;
  level_name_en: string;
  band_color: string;
  node_color: string;
  parent: string | null;
  name_bn: string;
  name_en: string;
  status: OfficeStatus;
  station_code: string | null;
  lat: string | null;
  lon: string | null;
  address: string;
  phone: string;
  email: string;
  sort: number;
  has_store: boolean;
  roles_count: number;
  holders_count: number;
  children: OfficeNode[];
}

export type OfficeDetail = Omit<
  OfficeNode,
  'children' | 'roles_count' | 'holders_count' | 'level_rank' | 'band_color' | 'node_color'
> &
  Partial<Pick<OfficeNode, 'level_name_bn' | 'level_name_en'>>;

export interface RoleHolder {
  user_id: string;
  employee_id: string;
  name_bn: string;
  name_en: string;
  designation_bn: string;
  designation_en: string;
  mobile: string | null;
  email: string | null;
}

export interface OfficeRole {
  code: string;
  name_bn: string;
  name_en: string;
  is_active: boolean;
  office: string;
  post: string;
  role_type: 'MONITORING' | 'END_USER' | string;
  dashboard_type: string;
  scope_mode: string;
  auto_include: boolean;
  own_records_only: boolean;
  map_view: boolean;
  map_edit: boolean;
  permissions: string[];
  extra_offices: string[];
  excluded_offices: string[];
  reaches_stores: number;
  holders: RoleHolder[];
}

export interface OfficeInput {
  level?: string;
  parent?: string | null;
  display_code?: string;
  name_bn: string;
  name_en: string;
  status?: OfficeStatus;
  station_code?: string | null;
  address?: string;
  phone?: string;
  email?: string;
}

export interface EmployeeRow {
  id: string;
  name_bn: string;
  name_en: string;
  designation: string;
  office: string;
  mobile: string | null;
  email: string | null;
  has_login: boolean;
  is_active: boolean;
}

export interface Paged<T> {
  count: number;
  results: T[];
}

const BASE = '/api/v1/br';
// Office keys hold a slash (SSAE/WAY-CML); the server route takes it as a path, so it is not encoded.
const officePath = (key: string) => `${BASE}/offices/${key}/`;

export const brOrgKeys = {
  tree: ['br-org', 'tree'] as const,
  office: (key: string) => ['br-org', 'office', key] as const,
  roles: (key: string) => ['br-org', 'roles', key] as const,
};

export const fetchOfficeTree = () => apiFetch<OfficeNode[]>(`${BASE}/offices/tree/`);
export const fetchOffice = (key: string) => apiFetch<OfficeDetail>(officePath(key));
export const fetchOfficeRoles = (key: string) => apiFetch<OfficeRole[]>(`${officePath(key)}roles/`);

export function useOfficeTree() {
  return useQuery({ queryKey: brOrgKeys.tree, queryFn: fetchOfficeTree });
}

export function useOffice(key: string | null) {
  return useQuery({
    queryKey: brOrgKeys.office(key ?? ''),
    queryFn: () => fetchOffice(key as string),
    enabled: key !== null,
  });
}

/** Roles need `br.roles.manage`; pass `enabled=false` for people who only read the chart. */
export function useOfficeRoles(key: string | null, enabled: boolean) {
  return useQuery({
    queryKey: brOrgKeys.roles(key ?? ''),
    queryFn: () => fetchOfficeRoles(key as string),
    enabled: enabled && key !== null,
  });
}

function useRefreshing<TVars, TOut>(fn: (vars: TVars) => Promise<TOut>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-org'] }),
  });
}

export const useCreateOffice = () =>
  useRefreshing((body: OfficeInput) =>
    apiFetch<OfficeDetail>(`${BASE}/offices/`, { method: 'POST', body }),
  );

export const useUpdateOffice = () =>
  useRefreshing((v: { key: string; body: Partial<OfficeInput> }) =>
    apiFetch<OfficeDetail>(officePath(v.key), { method: 'PATCH', body: v.body }),
  );

export const useDeactivateOffice = () =>
  useRefreshing((key: string) =>
    apiFetch<OfficeDetail>(officePath(key), { method: 'PATCH', body: { status: 'INACTIVE' } }),
  );

export const useCreateRole = () =>
  useRefreshing((v: { office: string; template: string }) =>
    apiFetch<OfficeRole>(`${officePath(v.office)}roles/`, {
      method: 'POST',
      body: { template: v.template },
    }),
  );

/** Employees of the offices the caller's HRM scope reaches. */
export const fetchEmployees = (query: Record<string, string>) =>
  apiFetch<Paged<EmployeeRow>>(`${BASE}/employees/`, { query });

export const useAssignUser = () =>
  useRefreshing((v: { employee: string; roles: string[] }) =>
    apiFetch<{ user_id: string; username: string; link_sent: boolean }>(`${BASE}/users/`, {
      method: 'POST',
      body: v,
    }),
  );
