import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch, apiUpload } from './client';
import { downloadFile } from './imports';

/** Typed client for the BR item endpoints (docs/API.md, prompts 3.1 and 3.2). */
const BASE = '/api/v1/br';

export type CleanupDecision = 'NEW' | 'MERGE' | 'SKIP';

export interface CleanupReport {
  raw_rows: number;
  groups: number;
  new_items: number;
  merged: number;
  skipped: number;
  flagged_rows: number;
  flagged_groups: number;
  items_created?: number;
  items_merged?: number;
  pools_set?: number;
}

export interface CleanupBatch {
  id: string;
  source_name: string;
  status: 'DRAFT' | 'APPROVED';
  raw_rows: number;
  created_at: string;
  approved_at: string | null;
  report: CleanupReport;
}

export interface CleanupVariant {
  line: string;
  raw_name: string;
  pool: string;
  grade: string;
  condition: string;
  flag: string;
}

export interface CleanupGroup {
  id: string;
  key: string;
  name_bn: string;
  name_en: string;
  group_code: string;
  pool_codes: string[];
  unit_code: string;
  gauge: string;
  rail_section: string;
  decision: CleanupDecision;
  merge_item: string | null;
  merge_item_code: string | null;
  item_code: string | null;
  flagged: boolean;
  flag_reasons: string[];
  variants: CleanupVariant[];
  /** Other names of the batch that may be the same item. */
  similar?: string[];
}

export interface CleanupDetail extends CleanupBatch {
  groups: CleanupGroup[];
}

export type CleanupGroupPatch = Partial<
  Pick<
    CleanupGroup,
    | 'name_bn'
    | 'name_en'
    | 'group_code'
    | 'pool_codes'
    | 'unit_code'
    | 'gauge'
    | 'rail_section'
    | 'decision'
    | 'merge_item'
  >
>;

const KEY = ['br-items', 'cleanup'] as const;

export const useCleanupBatches = () =>
  useQuery({
    queryKey: [...KEY, 'list'],
    queryFn: () => apiFetch<CleanupBatch[]>(`${BASE}/item-cleanup/`),
  });

export const useCleanupBatch = (id: string | undefined, flaggedOnly: boolean, q: string) =>
  useQuery({
    queryKey: [...KEY, 'detail', id, flaggedOnly, q],
    enabled: Boolean(id),
    queryFn: () =>
      apiFetch<CleanupDetail>(`${BASE}/item-cleanup/${id}/`, {
        query: { flagged: flaggedOnly ? '1' : undefined, q: q || undefined },
      }),
  });

function useRefresh() {
  const client = useQueryClient();
  return () => client.invalidateQueries({ queryKey: KEY });
}

export function useUploadCleanup() {
  const refresh = useRefresh();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append('file', file);
      return apiUpload<CleanupBatch>(`${BASE}/item-cleanup/`, form);
    },
    onSuccess: refresh,
  });
}

export function useUpdateCleanupGroup(batchId: string) {
  const refresh = useRefresh();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: ({ id, patch }: { id: string; patch: CleanupGroupPatch }) =>
      apiFetch<CleanupGroup>(`${BASE}/item-cleanup/${batchId}/groups/${id}/`, {
        method: 'PATCH',
        body: patch,
      }),
    onSuccess: refresh,
  });
}

export function useApproveCleanup() {
  const refresh = useRefresh();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (batchId: string) =>
      apiFetch<CleanupBatch>(`${BASE}/item-cleanup/${batchId}/approve/`, { method: 'POST' }),
    onSuccess: refresh,
  });
}

export const downloadCleanupMapping = (batchId: string) =>
  downloadFile(`${BASE}/item-cleanup/${batchId}/export/`, 'item-mapping.xlsx');

// ---------------------------------------------------------------- the item master (3.3)
export interface MasterRow {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
  unit: string;
  group: string;
  pools: string[];
  gauge: string;
  rail_section: string;
  sanction_scale_default: string | null;
  reorder_default: string | null;
  docs: number;
}

export interface MasterList {
  kpis: { items: number; with_pools: number; with_sanction: number; with_papers: number };
  count: number;
  results: MasterRow[];
}

export interface MasterFilters {
  q: string;
  pool: string;
  gauge: string;
  page: number;
}

export interface SimilarItem {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
  match: 'same' | 'old_spelling';
}

export interface ItemProfile {
  gauge: string;
  rail_section: string;
  sanction_scale_default: string | null;
  spec_bn: string;
  spec_en: string;
  legacy_names: string[];
  allowed_pool_ids: string[];
}

export interface OfficeSetting {
  office: string;
  sanction_scale: string | null;
  is_enabled: boolean;
}

export interface ReorderRow {
  pool: string;
  office: string | null;
  level: string;
}

export interface NewItem {
  name_bn: string;
  name_en?: string;
  group_code?: string;
  unit_code?: string;
  gauge?: string;
  rail_section?: string;
  pool_codes: string[];
  confirm_similar?: boolean;
}

const MKEY = ['br-items', 'master'] as const;

export const useItemMaster = (filters: MasterFilters) =>
  useQuery({
    queryKey: [...MKEY, 'list', filters],
    queryFn: () =>
      apiFetch<MasterList>(`${BASE}/items/`, {
        query: {
          q: filters.q || undefined,
          pool: filters.pool || undefined,
          gauge: filters.gauge || undefined,
          page: filters.page,
          page_size: 25,
        },
      }),
  });

/** Items with the same clean name; asks only once the name is long enough to mean something. */
export const useSimilarItems = (name: string) =>
  useQuery({
    queryKey: [...MKEY, 'similar', name],
    enabled: name.trim().length >= 3,
    queryFn: () => apiFetch<SimilarItem[]>(`${BASE}/items/similar/`, { query: { name } }),
  });

export const useItemProfile = (id: string | null) =>
  useQuery({
    queryKey: [...MKEY, 'profile', id],
    enabled: Boolean(id),
    queryFn: () => apiFetch<ItemProfile>(`${BASE}/items/${id}/profile/`),
  });

export const useOfficeSettings = (id: string | null) =>
  useQuery({
    queryKey: [...MKEY, 'office', id],
    enabled: Boolean(id),
    queryFn: () => apiFetch<OfficeSetting[]>(`${BASE}/items/${id}/office-settings/`),
  });

export const useReorderLevels = (id: string | null) =>
  useQuery({
    queryKey: [...MKEY, 'reorder', id],
    enabled: Boolean(id),
    queryFn: () => apiFetch<ReorderRow[]>(`${BASE}/items/${id}/reorder-levels/`),
  });

function useRefreshMaster() {
  const client = useQueryClient();
  return () => client.invalidateQueries({ queryKey: MKEY });
}

export function useCreateItem() {
  const refresh = useRefreshMaster();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (body: NewItem) => apiFetch<MasterRow>(`${BASE}/items/`, { method: 'POST', body }),
    onSuccess: refresh,
  });
}

export function useSaveProfile(id: string) {
  const refresh = useRefreshMaster();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (body: Partial<ItemProfile>) =>
      apiFetch<ItemProfile>(`${BASE}/items/${id}/profile/`, { method: 'PUT', body }),
    onSuccess: refresh,
  });
}

export function useReclassifyItem(id: string) {
  const refresh = useRefreshMaster();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (body: { unit_code?: string; group_code?: string }) =>
      apiFetch<MasterRow>(`${BASE}/items/${id}/classification/`, { method: 'PATCH', body }),
    onSuccess: refresh,
  });
}

export function useSaveOfficeSetting(id: string) {
  const refresh = useRefreshMaster();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (body: { office: string; sanction_scale?: string | null; is_enabled?: boolean }) =>
      apiFetch<OfficeSetting>(`${BASE}/items/${id}/office-settings/`, { method: 'PUT', body }),
    onSuccess: refresh,
  });
}

export function useSaveReorder(id: string) {
  const refresh = useRefreshMaster();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (body: { pool: string; office: string | null; level: string | null }) =>
      apiFetch<ReorderRow>(`${BASE}/items/${id}/reorder-levels/`, { method: 'PUT', body }),
    onSuccess: refresh,
  });
}

/** Core's item update (names only here); the BR attributes go through the profile endpoint. */
export function useRenameItem(id: string) {
  const refresh = useRefreshMaster();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (body: { name_bn: string; name_en: string }) =>
      apiFetch<{ id: string }>(`/api/v1/items/${id}/`, { method: 'PATCH', body }),
    onSuccess: refresh,
  });
}

export interface ItemImportReport {
  rows: number;
  created: number;
  saved: boolean;
  errors: { row: number; field: string; code: string }[];
}

/** POST /br/items/import/: the item master from Excel with the BR columns (D-BR-058). */
export function useImportItems() {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: ({ file, checkOnly }: { file: File; checkOnly: boolean }) => {
      const form = new FormData();
      form.append('file', file);
      return apiUpload<ItemImportReport>(
        `${BASE}/items/import/${checkOnly ? '?check=1' : ''}`,
        form,
      );
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-items'] }),
  });
}

export const downloadItemTemplate = () =>
  downloadFile(`${BASE}/items/import/template/`, 'items-template.xlsx');
