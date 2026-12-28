import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';

/** Typed client for the BR store settings endpoints (docs/API.md, prompt 4.1). */
const BASE = '/api/v1/br/store-settings';

export interface EnforcementDefaults {
  incharge: Record<string, { on: boolean; name_en: string; name_bn: string }>;
  inspection_transfer: boolean;
  inspection_min_value: number;
}

export interface Override {
  office: string;
  txn_type: string;
  incharge_required: boolean | null;
  inspection_required: boolean | null;
  reason: string;
}

export interface ChainRow {
  doc_type: string;
  name_en: string;
  name_bn: string;
  setting: string;
  chain: string[];
  incharge_txn: string | null;
}

export interface WorkType {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
  sort: number;
  is_active: boolean;
}

export interface StoreOffice {
  key: string;
  name_bn: string;
  name_en: string;
}

export interface PoolRef {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
}

export interface StoreSettings {
  enforcement: { defaults: EnforcementDefaults; overrides: Override[] };
  approver_subdiv: 'aen' | 'saen' | 'either';
  chains: ChainRow[];
  work_types: WorkType[];
  pools: PoolRef[];
  offices: StoreOffice[];
}

const KEY = ['br-store-settings'] as const;

export const useStoreSettings = () =>
  useQuery({ queryKey: [...KEY, 'all'], queryFn: () => apiFetch<StoreSettings>(`${BASE}/`) });

function useWrite<I, O>(run: (input: I) => Promise<O>) {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: run,
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}

export const useSaveDefaults = () =>
  useWrite(
    (
      body: Partial<{
        incharge: Record<string, boolean>;
        inspection_transfer: boolean;
        inspection_min_value: number;
      }> & { reason: string },
    ) => apiFetch<EnforcementDefaults>(`${BASE}/defaults/`, { method: 'PUT', body }),
  );

export const useSaveOverride = () =>
  useWrite(
    (body: {
      office: string;
      txn_type: string;
      incharge_required?: boolean | null;
      inspection_required?: boolean | null;
      reason: string;
    }) => apiFetch<Override[]>(`${BASE}/overrides/`, { method: 'PUT', body }),
  );

export const useSaveChain = () =>
  useWrite((body: { doc_type: string; chain: string[]; reason: string }) =>
    apiFetch<ChainRow[]>(`${BASE}/chains/`, { method: 'PUT', body }),
  );

export const useSaveApprover = () =>
  useWrite((body: { mode: string; reason: string }) =>
    apiFetch<{ approver_subdiv: string }>(`${BASE}/approver/`, { method: 'PUT', body }),
  );

export const useSaveWorkType = () =>
  useWrite((input: { id?: string; body: Partial<Omit<WorkType, 'id'>> }) =>
    input.id
      ? apiFetch<WorkType>(`${BASE}/work-types/${input.id}/`, { method: 'PATCH', body: input.body })
      : apiFetch<WorkType>(`${BASE}/work-types/`, { method: 'POST', body: input.body }),
  );

export interface ItemChoice {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
}

/** Items for the "add a limit" picker: the item master list (`GET /br/items/?q=`). */
export const useItemChoices = (q: string) =>
  useQuery({
    queryKey: [...KEY, 'items', q],
    enabled: q.trim().length >= 2,
    queryFn: () =>
      apiFetch<{ results: ItemChoice[] }>('/api/v1/br/items/', {
        query: { q, page_size: 20 },
      }).then((r) => r.results),
  });
