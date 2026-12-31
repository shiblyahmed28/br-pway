import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import type { PaperReversal } from './brReversal';
import type { Page } from './paged';

/** Typed client for unused items that come back (docs/API.md, 13.7). The In-Charge answers under Approvals. */
export type ReturnStage = 'WAITING' | 'SENT_BACK' | 'POSTED' | 'REJECTED' | 'CANCELLED';

export interface ReturnPaper {
  id: string;
  stage: ReturnStage;
  /** The approver's words. */
  note: string;
  office: string;
  /** The requisition or the challan the items left on. */
  number: string;
  line_no: number | null;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  uom: string;
  qty: string | number;
  pool: string;
  grade: string;
  reason: string;
  at: string;
  /** The person who looks wrote it: only they may correct or withdraw it. */
  mine: boolean;
  reversal?: PaperReversal | null;
}

const BASE = '/api/v1/br/returns';

export const useReturnPapers = () =>
  useQuery({
    queryKey: ['br-unused'],
    queryFn: () => apiFetch<Page<ReturnPaper>>(`${BASE}/`, { query: { page_size: 50 } }),
  });

function useStep<T extends { id: string }>(step: 'submit' | 'cancel') {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: ({ id, ...body }: T) =>
      apiFetch<ReturnPaper>(`${BASE}/${id}/${step}/`, { method: 'POST', body }),
    onSuccess: () =>
      Promise.all(
        ['br-unused', 'br-req', 'br-out', 'br-m'].map((key) =>
          client.invalidateQueries({ queryKey: [key] }),
        ),
      ),
  });
}
/** Correct one that was sent back and send it again. */
export const useCorrectReturn = () =>
  useStep<{ id: string; qty: string; reason?: string }>('submit');
export const useCancelReturn = () => useStep<{ id: string }>('cancel');
