import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import type { Page } from './paged';

/** Typed client for the BR damage and pool move endpoints (docs/API.md, prompt 4.6). */
export interface MoveRow {
  id: string;
  stage: string;
  office: string;
  reason: string;
  note: string;
  item: string | null;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  pool: string;
  grade: string;
  qty: string;
  challan_no?: string;
  to_pool?: string;
  created_at: string;
}

export interface DamageInput {
  office: string;
  item: string;
  pool: string;
  grade: string;
  qty: string;
  reason: string;
}
export interface MoveInput {
  office: string;
  item: string;
  grade: string;
  from_pool: string;
  to_grade?: string;
  to_pool: string;
  qty: string;
  reason: string;
}

const list = (kind: 'damage' | 'pool-moves') => () =>
  apiFetch<Page<MoveRow>>(`/api/v1/br/${kind}/`, { query: { page_size: 100 } });

export const useDamageList = () =>
  useQuery({ queryKey: ['br-move', 'damage'], queryFn: list('damage') });
export const useMoveList = () =>
  useQuery({ queryKey: ['br-move', 'moves'], queryFn: list('pool-moves') });

function useSend<T>(path: string) {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (body: T) => apiFetch<MoveRow>(path, { method: 'POST', body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-move'] }),
  });
}
export const useProposeDamage = () => useSend<DamageInput>('/api/v1/br/damage/');
export const usePoolMove = () => useSend<MoveInput>('/api/v1/br/pool-moves/');

export function useCancelDamage() {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (id: string) =>
      apiFetch<MoveRow>(`/api/v1/br/damage/${id}/cancel/`, { method: 'POST' }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-move'] }),
  });
}
