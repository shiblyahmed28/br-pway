import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch, apiUpload } from './client';

/** Typed client for the BR office, role and HRM endpoints (docs/API.md, prompts 1.3 and 1.4). */
export type OfficeStatus = 'PROPOSED' | 'PREPARING' | 'LIVE' | 'CLOSED';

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
  /** What everybody reads: SSAE/WAY-রাজবাড়ী. The server makes it from the place. */
  name_bn: string;
  name_en: string;
  /** What the Admin types: রাজবাড়ী. */
  place_bn?: string;
  place_en?: string;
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
  /** Stands in for the holder of the post now. */
  acting?: boolean;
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

export interface EmployeeRole {
  code: string;
  role_type: string;
  office: string;
}

export interface EmployeeRow {
  id: string;
  employee_no: string | null;
  designation_name_bn: string;
  designation_name_en: string;
  username: string | null;
  user_id: string | null;
  login_active: boolean | null;
  roles: EmployeeRole[];
  photo_id: string | null;
  signature_id: string | null;
  gang: string | null;
  staff_type: string;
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

export const ALL_OFFICES = '*';

/** The posts the role templates define, for the New role dialog (D-BR-062). */
export const useRoleTemplatePosts = (enabled: boolean) =>
  useQuery({
    queryKey: ['br-org', 'role-templates'],
    queryFn: () =>
      apiFetch<{ post: string; name_en: string; name_bn: string }[]>('/api/v1/br/role-templates/'),
    enabled,
  });

/** Roles need `br.roles.manage`; pass `enabled=false` for people who only read the chart. `ALL_OFFICES` lists every
 *  office in the caller's reach (D-BR-060). */
export function useOfficeRoles(key: string | null, enabled: boolean) {
  return useQuery({
    queryKey: brOrgKeys.roles(key ?? ''),
    queryFn: () =>
      key === ALL_OFFICES
        ? apiFetch<OfficeRole[]>('/api/v1/br/roles/')
        : fetchOfficeRoles(key as string),
    enabled: enabled && key !== null,
  });
}

function useRefreshing<TVars, TOut>(fn: (vars: TVars) => Promise<TOut>) {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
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
    apiFetch<OfficeDetail>(officePath(key), { method: 'PATCH', body: { status: 'CLOSED' } }),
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

export interface Designation {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
  staff_type: string;
  is_active: boolean;
}

export interface EmployeeInput {
  employee_no?: string | null;
  name_bn: string;
  name_en: string;
  designation: string;
  office: string;
  gang?: string | null;
  mobile?: string | null;
  email?: string | null;
}

export interface Section {
  id: string;
  office: string;
  name_bn: string;
  name_en: string;
  km_from: string | null;
  km_to: string | null;
  is_active: boolean;
}

export interface Gang {
  id: string;
  office: string;
  section: string;
  section_name_bn?: string;
  section_name_en?: string;
  number: string;
  km_from: string | null;
  km_to: string | null;
  mate_count: number;
  keyman_count: number;
  wayman_count: number;
  is_active: boolean;
}

export interface RoleInput {
  dashboard_type?: string;
  role_type?: string;
  scope_mode?: string;
  auto_include?: boolean;
  map_view?: boolean;
  map_edit?: boolean;
  permissions?: string[];
  extra_offices?: string[];
  excluded_offices?: string[];
}

export const useDesignations = () =>
  useQuery({
    queryKey: ['br-org', 'designations'],
    queryFn: () => apiFetch<Paged<Designation>>(`${BASE}/designations/`, { query: { active: 1 } }),
    staleTime: 5 * 60_000,
  });

export function useEmployees(query: Record<string, string>, enabled = true) {
  return useQuery({
    queryKey: ['br-org', 'employees', query],
    queryFn: () => fetchEmployees(query),
    enabled,
  });
}

export const useCreateEmployee = () =>
  useRefreshing((body: EmployeeInput) =>
    apiFetch<EmployeeRow>(`${BASE}/employees/`, { method: 'POST', body }),
  );

export const useUpdateEmployee = () =>
  useRefreshing((v: { id: string; body: Partial<EmployeeInput> & { is_active?: boolean } }) =>
    apiFetch<EmployeeRow>(`${BASE}/employees/${v.id}/`, { method: 'PATCH', body: v.body }),
  );

export type PictureKind = 'photo' | 'signature';

export const useSetPicture = () =>
  useRefreshing((v: { id: string; kind: PictureKind; file: File }) => {
    const form = new FormData();
    form.append('file', v.file);
    return apiUpload<EmployeeRow>(`${BASE}/employees/${v.id}/${v.kind}/`, form);
  });

export const useClearPicture = () =>
  useRefreshing((v: { id: string; kind: PictureKind }) =>
    apiFetch<EmployeeRow>(`${BASE}/employees/${v.id}/${v.kind}/`, { method: 'DELETE' }),
  );

export const useResetLogin = () =>
  useRefreshing((userId: string) =>
    apiFetch<{ link_sent: boolean }>(`${BASE}/users/${userId}/reset/`, { method: 'POST' }),
  );

export const useDeactivateLogin = () =>
  useRefreshing((userId: string) =>
    apiFetch<{ is_active: boolean }>(`${BASE}/users/${userId}/deactivate/`, { method: 'POST' }),
  );

export const useActivateLogin = () =>
  useRefreshing((userId: string) =>
    apiFetch<{ is_active: boolean }>(`${BASE}/users/${userId}/activate/`, { method: 'POST' }),
  );

/** The office roles of a person who has a login: the list replaces the one held. */
export const useChangeRoles = () =>
  useRefreshing((v: { userId: string; roles: string[] }) =>
    apiFetch<{ roles: string[] }>(`${BASE}/users/${v.userId}/roles/`, {
      method: 'PUT',
      body: { roles: v.roles },
    }),
  );

export const useUpdateRole = () =>
  useRefreshing((v: { office: string; code: string; body: RoleInput }) =>
    apiFetch<OfficeRole>(`${officePath(v.office)}roles/${v.code}/`, {
      method: 'PATCH',
      body: v.body,
    }),
  );

export function useSections(office: string | null) {
  return useQuery({
    queryKey: ['br-org', 'sections', office],
    queryFn: () =>
      apiFetch<Paged<Section>>(`${BASE}/sections/`, {
        query: { office: office ?? '', page_size: 100 },
      }),
    enabled: office !== null,
  });
}

export function useGangs(office: string | null) {
  return useQuery({
    queryKey: ['br-org', 'gangs', office],
    queryFn: () =>
      apiFetch<Paged<Gang>>(`${BASE}/gangs/`, { query: { office: office ?? '', page_size: 100 } }),
    enabled: office !== null,
  });
}

export const useSaveSection = () =>
  useRefreshing((v: { id?: string; body: Partial<Section> & { office?: string } }) =>
    v.id
      ? apiFetch<Section>(`${BASE}/sections/${v.id}/`, { method: 'PATCH', body: v.body })
      : apiFetch<Section>(`${BASE}/sections/`, { method: 'POST', body: v.body }),
  );

export const useSaveGang = () =>
  useRefreshing((v: { id?: string; body: Partial<Gang> }) =>
    v.id
      ? apiFetch<Gang>(`${BASE}/gangs/${v.id}/`, { method: 'PATCH', body: v.body })
      : apiFetch<Gang>(`${BASE}/gangs/`, { method: 'POST', body: v.body }),
  );
