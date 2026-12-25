import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import type { Page } from './paged';

/** Typed client for the BR purchase requisition endpoints (docs/API.md, prompt 5.3). */
export interface PrHead {
  id: string;
  no: string;
  office: { key: string; name_bn: string; name_en: string };
  status: string;
  justification: string;
  est_total: number;
  note: string;
  closed_reason: string;
  created_at: string;
  lines_count: number;
  approved_total: number;
  received_total: number;
  percent: number;
}
export interface PrLineRow {
  line_no: number;
  item: string;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  uom: string;
  pool: string;
  qty: number;
  approved_qty: number | null;
  est_rate: number | null;
  qty_received: number;
  done: boolean;
}
export interface PrDoc extends PrHead {
  lines: PrLineRow[];
  can_approve: boolean;
  waiting_on: string[];
  timeline: { at: string; action: string; actor: string | null }[];
}
export interface PrInput {
  office?: string;
  justification?: string;
  lines?: { item: string; pool: string; qty: string; est_rate?: string }[];
}
export interface OpenPr {
  no: string;
  justification: string;
  lines: {
    item: string;
    item_code: string;
    item_name_bn: string;
    item_name_en: string;
    pool: string;
    uom: string;
    ft_in: boolean;
    approved_qty: number;
    qty_received: number;
    remaining: number;
    est_rate: number | null;
  }[];
}

const BASE = '/api/v1/br/purchase-requisitions';
const KEY = ['br-pr'];

export const usePrList = () =>
  useQuery({
    queryKey: [...KEY, 'list'],
    queryFn: () => apiFetch<Page<PrHead>>(`${BASE}/`, { query: { page_size: 100 } }),
  });
export const usePr = (id: string | undefined) =>
  useQuery({
    queryKey: [...KEY, 'one', id],
    enabled: Boolean(id),
    queryFn: () => apiFetch<PrDoc>(`${BASE}/${id}/`),
  });
export const useOpenPrLines = (office: string | undefined) =>
  useQuery({
    queryKey: [...KEY, 'open', office],
    enabled: Boolean(office),
    queryFn: () => apiFetch<{ results: OpenPr[] }>(`${BASE}/open-lines/`, { query: { office } }),
  });

function useAct<T>(method: 'POST' | 'PATCH', path: (a: T) => string, body: (a: T) => unknown) {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (a: T) => apiFetch<PrDoc>(path(a), { method, body: body(a) }),
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}
export const useCreatePr = () =>
  useAct<PrInput>(
    'POST',
    () => `${BASE}/`,
    (b) => b,
  );
export const useUpdatePr = () =>
  useAct<PrInput & { id: string }>(
    'PATCH',
    (a) => `${BASE}/${a.id}/`,
    (a) => ({ justification: a.justification, lines: a.lines }),
  );
const useStep = <T extends { id: string }>(name: string) =>
  useAct<T>(
    'POST',
    (a) => `${BASE}/${a.id}/${name}/`,
    (a) => {
      const rest: Record<string, unknown> = { ...a };
      delete rest.id;
      return Object.keys(rest).length ? rest : undefined;
    },
  );
export const useSubmitPr = () => useStep<{ id: string }>('submit');
export const useCancelPr = () => useStep<{ id: string }>('cancel');
export const useApprovePr = () =>
  useStep<{ id: string; quantities?: Record<string, string>; comment?: string }>('approve');
export const useSendBackPr = () => useStep<{ id: string; comment: string }>('send-back');
export const useRejectPr = () => useStep<{ id: string; comment: string }>('reject');
export const useClosePr = () => useStep<{ id: string; reason: string }>('close');
