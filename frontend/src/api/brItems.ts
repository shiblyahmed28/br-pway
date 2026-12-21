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
}

export interface CleanupDetail extends CleanupBatch {
  groups: CleanupGroup[];
}

export type CleanupGroupPatch = Partial<
  Pick<
    CleanupGroup,
    'name_bn' | 'name_en' | 'pool_codes' | 'unit_code' | 'gauge' | 'rail_section' | 'decision'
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
    mutationFn: (batchId: string) =>
      apiFetch<CleanupBatch>(`${BASE}/item-cleanup/${batchId}/approve/`, { method: 'POST' }),
    onSuccess: refresh,
  });
}

export const downloadCleanupMapping = (batchId: string) =>
  downloadFile(`${BASE}/item-cleanup/${batchId}/export/`, 'item-mapping.xlsx');
