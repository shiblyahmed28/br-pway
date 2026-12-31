import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import { downloadFile } from './imports';
import type { Page } from './paged';

/** Typed client for the BR current stock and the approvals inbox (docs/API.md, prompt 4.8). */
export interface StockRow {
  over_sanction?: boolean;
  office: string;
  office_name_bn: string;
  office_name_en: string;
  item: string;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  uom: string;
  pool: string;
  grade: string;
  gauge: string;
  unrestricted: string;
  reserved: string;
  quality: string;
  blocked: string;
  returns: string;
  in_transfer: string;
  on_hand: string;
  sanction_scale: string | null;
  reorder_level: string | null;
  value: string;
  below_reorder: boolean;
  out_of_stock: boolean;
}
export interface StockPage extends Page<StockRow> {
  totals: Record<string, string>;
  offices: { key: string; name_bn: string; name_en: string }[];
  pools?: { code: string; name_bn: string; name_en: string }[];
  grades?: { code: string; name_bn: string; name_en: string }[];
}
export interface StockQuery {
  office: string[];
  pool: string;
  grade: string;
  gauge: string;
  q: string;
  below_reorder: boolean;
  out_of_stock: boolean;
  page: number;
}

const queryOf = (f: Partial<StockQuery>) => {
  const out: Record<string, string | string[]> = {};
  if (f.office?.length) out.office = f.office;
  for (const k of ['pool', 'grade', 'gauge', 'q'] as const) if (f[k]) out[k] = f[k] as string;
  if (f.below_reorder) out.below_reorder = 'true';
  if (f.out_of_stock) out.out_of_stock = 'true';
  return out;
};

export const useStock = (f: StockQuery) =>
  useQuery({
    queryKey: ['br-stock', f],
    queryFn: () =>
      apiFetch<StockPage>('/api/v1/br/stock/', {
        query: { ...queryOf(f), page: f.page, page_size: 50 },
      }),
    placeholderData: keepPreviousData,
  });

export const exportStock = (f: StockQuery, format: 'xlsx' | 'pdf') => {
  const params = new URLSearchParams({ fmt: format });
  for (const [k, v] of Object.entries(queryOf(f))) {
    if (Array.isArray(v)) v.forEach((x) => params.append(k, x));
    else params.set(k, v);
  }
  return downloadFile(`/api/v1/br/stock/export/?${params.toString()}`, `stock.${format}`);
};

export interface InboxRow {
  id: string;
  type: string;
  type_name_en: string;
  type_name_bn: string;
  number: string;
  document_id: string;
  office: string;
  office_name_bn: string;
  office_name_en: string;
  detail_bn: string;
  detail_en: string;
  requester_bn: string;
  requester_en: string;
  why: { step: number; of: number; resolver: string; mode: string };
  waiting_minutes: number;
  link: string;
}
export interface InboxPage extends Page<InboxRow> {
  counts: Record<string, number>;
}

export const useInbox = (type: string) =>
  useQuery({
    queryKey: ['br-inbox', type],
    queryFn: () =>
      apiFetch<InboxPage>('/api/v1/br/approvals/inbox/', {
        query: { type: type || undefined, page_size: 100 },
      }),
  });

export interface WaitingLine {
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  qty: number;
  uom: string;
  pool: string;
  grade: string;
  note: string;
  to_pool?: string;
  to_grade?: string;
  system_qty?: number;
  counted_qty?: number;
}
export interface Waiting extends InboxRow {
  facts: { key: string; value_bn: string; value_en: string }[];
  lines: WaitingLine[];
  papers: { id: string; name: string; size: number }[];
}

/** One waiting document, by its approval or its own id (the messages carry the document). */
export const useWaiting = (id: string) =>
  useQuery({
    queryKey: ['br-waiting', id], // apart from the inbox: an answered document is not there any more
    meta: { silent: true }, // the drawer says it itself
    enabled: id !== '',
    retry: false,
    queryFn: () => apiFetch<Waiting>(`/api/v1/br/approvals/${id}/`),
  });

export function useAnswer() {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (a: { id: string; action: 'APPROVE' | 'REJECT' | 'RETURN'; comment?: string }) =>
      apiFetch<{ id: string; status: string }>(`/api/v1/br/approvals/${a.id}/act/`, {
        method: 'POST',
        body: { action: a.action, comment: a.comment ?? '' },
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-inbox'] }),
  });
}
