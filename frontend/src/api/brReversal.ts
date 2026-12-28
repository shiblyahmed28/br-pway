import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import type { Page } from './paged';

/** Typed client for the reversals of posted papers (docs/API.md, 13.1). */
export type ReversalKind =
  'stock_in' | 'direct_out' | 'requisition_issue' | 'return' | 'damage' | 'category_move' | 'count';
export type ReversalStage = 'WAITING' | 'SENT_BACK' | 'DONE' | 'REJECTED' | 'CANCELLED';

/** What a list of papers says about the newest request for each of them. */
export interface PaperReversal {
  stage: ReversalStage;
  number: string;
  reason: string;
}

export interface ReversalRow {
  id: string;
  kind: ReversalKind;
  paper_id: string;
  number: string;
  office: string;
  reason: string;
  stage: ReversalStage;
  note: string;
  reversal_number: string;
  asked_by: string;
  is_writer: boolean;
  created_at: string;
}

const BASE = '/api/v1/br/reversals/';
// the lists that show a paper's stage; the answer itself comes later, from the approver
const PAPERS = ['br-reversal', 'br-in', 'br-out', 'br-req', 'br-move', 'br-audit'];

export const useReversals = (office: string) =>
  useQuery({
    queryKey: ['br-reversal', office],
    queryFn: () => apiFetch<Page<ReversalRow>>(BASE, { query: { office, page_size: 100 } }),
  });

function useStep<T>(call: (body: T) => Promise<ReversalRow>) {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: call,
    onSuccess: () =>
      Promise.all(PAPERS.map((key) => client.invalidateQueries({ queryKey: [key] }))),
  });
}

export const useAskReversal = () =>
  useStep((body: { kind: ReversalKind; paper: string; reason: string }) =>
    apiFetch<ReversalRow>(BASE, { method: 'POST', body }),
  );
export const useResendReversal = () =>
  useStep(({ id, reason }: { id: string; reason: string }) =>
    apiFetch<ReversalRow>(`${BASE}${id}/submit/`, { method: 'POST', body: { reason } }),
  );
export const useCancelReversal = () =>
  useStep((id: string) => apiFetch<ReversalRow>(`${BASE}${id}/cancel/`, { method: 'POST' }));
