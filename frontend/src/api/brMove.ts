import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch, apiUpload } from './client';
import type { PaperReversal } from './brReversal';
import type { Page } from './paged';

/** Typed client for the BR damage and category move endpoints (docs/API.md). One paper holds one or more items. */
export interface MoveRowLine {
  item: string;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  uom: string;
  pool: string;
  grade: string;
  qty: string;
  to_pool: string;
  to_grade: string;
}
export interface MoveRow {
  id: string;
  stage: string;
  office: string;
  reason: string;
  note: string;
  lines: MoveRowLine[];
  /** How many files hang on it. */
  photos: number;
  challan_no?: string;
  /** The person who looks wrote it: only they may correct it. */
  mine: boolean;
  reversal?: PaperReversal | null;
  created_at: string;
}

export interface DamageInput {
  office: string;
  lines: { item: string; pool: string; grade: string; qty: string }[];
  reason: string;
}
export interface MoveInput {
  office: string;
  lines: {
    item: string;
    grade: string;
    from_pool: string;
    to_grade?: string;
    to_pool: string;
    qty: string;
  }[];
  reason: string;
}

type Kind = 'damage' | 'pool-moves';
const quiet = { silent: true }; // the page shows the reason itself

const list = (kind: Kind) => () =>
  apiFetch<Page<MoveRow>>(`/api/v1/br/${kind}/`, { query: { page_size: 100 } });

export const useDamageList = () =>
  useQuery({ queryKey: ['br-move', 'damage'], queryFn: list('damage') });
export const useMoveList = () =>
  useQuery({ queryKey: ['br-move', 'moves'], queryFn: list('pool-moves') });

/** Write a paper; with `id` one that was sent back is corrected and sent again. */
function useSend<T>(kind: Kind) {
  const client = useQueryClient();
  return useMutation({
    meta: quiet,
    mutationFn: ({ id, body }: { id?: string; body: T }) =>
      apiFetch<MoveRow>(`/api/v1/br/${kind}/${id ? `${id}/submit/` : ''}`, {
        method: 'POST',
        body,
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-move'] }),
  });
}
export const useSendDamage = () => useSend<DamageInput>('damage');
export const useSendMove = () => useSend<MoveInput>('pool-moves');

/** Photos of the damage; the approver opens them. */
export function useAddPhotos() {
  const client = useQueryClient();
  return useMutation({
    meta: quiet,
    mutationFn: async ({ id, files }: { id: string; files: File[] }) => {
      for (const file of files) {
        const form = new FormData();
        form.append('owner_type', 'br_store.damage');
        form.append('owner_id', id);
        form.append('file', file);
        await apiUpload('/api/v1/attachments/', form);
      }
    },
    onSettled: () => client.invalidateQueries({ queryKey: ['br-move'] }),
  });
}

function useCancel(kind: Kind) {
  const client = useQueryClient();
  return useMutation({
    meta: quiet,
    mutationFn: (id: string) =>
      apiFetch<MoveRow>(`/api/v1/br/${kind}/${id}/cancel/`, { method: 'POST' }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-move'] }),
  });
}
export const useCancelDamage = () => useCancel('damage');
export const useCancelMove = () => useCancel('pool-moves');
