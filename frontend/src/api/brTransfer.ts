import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { downloadFile } from './imports';
import { apiFetch } from './client';
import type { Page } from './paged';

/** Typed client for the BR store-to-store transfer endpoints (docs/API.md, prompt 5.1). */
export interface OfficeRef {
  key: string;
  name_bn: string;
  name_en: string;
}
export interface RequestLine {
  id: string;
  item: string;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  uom: string;
  pool: string;
  grade: string;
  qty_needed: number;
  qty_ordered: number;
}
export interface TransferRequest {
  id: string;
  no: string;
  office: OfficeRef;
  status: string;
  reason: string;
  needed_by: string | null;
  requisition_ref: string;
  note: string;
  created_at: string;
  lines: RequestLine[];
}
export interface Inspection {
  status: string;
  result: string;
  report: string;
  accepted_qty: number | null;
  reported_by: string;
  team: string[];
  papers?: { id: string; name: string }[];
}
export interface TransferOrder {
  id: string;
  stage: string;
  source: OfficeRef;
  destination: OfficeRef;
  resolver_office: OfficeRef;
  item: string;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  uom: string;
  pool: string;
  grade: string;
  qty: number;
  qty_received: number | null;
  shortage_qty: number;
  qty_returned: number;
  challan_no: string;
  gate_pass_no: string;
  inspection_required: boolean;
  carrier: { id: string; name_bn: string; name_en: string } | null;
  ordered_by_role: string;
  created_at: string;
  dispatched_at: string | null;
  received_at: string | null;
  request_line: string | null;
  order_text_bn?: string;
  shortage_reason?: string;
  note?: string;
  number?: string;
  inspection?: Inspection | null;
  /** Detail only: what this person may do, at the store that does the step. */
  actions?: string[];
}
export interface Source {
  office: string;
  office_name_bn: string;
  office_name_en: string;
  pool: string;
  free: number;
  reorder: number;
  spare: number;
  covers: boolean;
  distance_km: number | null;
}
export interface ItemRef {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
  uom: string;
}
export interface Person {
  id: string;
  name_bn: string;
  name_en: string;
}
export interface FinderQuery {
  item: string;
  grade: string;
  qty: string;
  pool?: string;
  for_office?: string;
}
export interface RequestInput {
  office: string;
  reason: string;
  needed_by?: string | null;
  requisition_ref?: string;
  lines: { item: string; pool?: string; grade: string; qty: string }[];
}
export interface OrderInput {
  request_line: string;
  source: string;
  qty: string;
  pool?: string;
  order_text?: string;
  carrier?: string | null;
  inspection?: boolean;
}

const KEY = ['br-transfer'];

export const useTransferRequests = () =>
  useQuery({
    queryKey: [...KEY, 'requests'],
    queryFn: () =>
      apiFetch<Page<TransferRequest>>('/api/v1/br/transfer-requests/', {
        query: { page_size: 100 },
      }),
  });
export const useTransferOrders = () =>
  useQuery({
    queryKey: [...KEY, 'orders'],
    queryFn: () =>
      apiFetch<Page<TransferOrder>>('/api/v1/br/transfer-orders/', { query: { page_size: 100 } }),
  });
export const useTransferOrder = (id: string | undefined) =>
  useQuery({
    queryKey: [...KEY, 'order', id],
    enabled: Boolean(id),
    queryFn: () => apiFetch<TransferOrder>(`/api/v1/br/transfer-orders/${id}/`),
  });
export const useFinder = (q: FinderQuery | null) =>
  useQuery({
    queryKey: [...KEY, 'finder', q],
    enabled: q !== null,
    queryFn: () =>
      apiFetch<{ results: Source[]; order_text_template?: string }>('/api/v1/br/availability/', {
        query: { ...q } as Record<string, string>,
      }),
  });
export const useTransferItems = (q: string, id?: string) =>
  useQuery({
    queryKey: [...KEY, 'items', q, id ?? ''],
    queryFn: () =>
      apiFetch<{ results: ItemRef[] }>('/api/v1/br/transfer-items/', {
        query: id ? { q, id } : { q },
      }),
  });
export const usePeople = (office: string | undefined) =>
  useQuery({
    queryKey: [...KEY, 'people', office],
    enabled: Boolean(office),
    queryFn: () =>
      apiFetch<{ results: Person[] }>('/api/v1/br/transfer-people/', { query: { office } }),
  });

function useAct<T, R = TransferOrder>(path: (a: T) => string, body: (a: T) => unknown) {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (a: T) => apiFetch<R>(path(a), { method: 'POST', body: body(a) }),
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}
export const useCreateRequest = () =>
  useAct<RequestInput, TransferRequest>(
    () => '/api/v1/br/transfer-requests/',
    (b) => b,
  );
export const useRejectRequest = () =>
  useAct<{ id: string; reason: string }, TransferRequest>(
    (a) => `/api/v1/br/transfer-requests/${a.id}/reject/`,
    (a) => ({ reason: a.reason }),
  );
export const usePlaceOrder = () =>
  useAct<OrderInput>(
    () => '/api/v1/br/transfer-orders/',
    (b) => b,
  );
const useStep = <T extends { id: string }>(name: string) =>
  useAct<T>(
    (a) => `/api/v1/br/transfer-orders/${a.id}/${name}/`,
    (a) => {
      const rest: Record<string, unknown> = { ...a };
      delete rest.id;
      return Object.keys(rest).length ? rest : undefined;
    },
  );
export const useDispatch = () => useStep<{ id: string; carrier: string }>('dispatch');
export const useReceive = () =>
  useStep<{ id: string; qty_received: string; shortage_reason?: string }>('receive');
export const useCancelOrder = () => useStep<{ id: string }>('cancel');
export const useAssignTeam = () => useStep<{ id: string; team: string[] }>('inspection/team');
export const useSubmitReport = () =>
  useStep<{ id: string; result: string; report: string; accepted_qty?: string }>(
    'inspection/report',
  );
export const useApproveReport = () => useStep<{ id: string }>('inspection/approve');

/** The Bangla challan or gate pass of a dispatched transfer, as a PDF download. */
export const printPaper = (id: string, kind: 'challan' | 'gate-pass', no: string) =>
  downloadFile(`/api/v1/br/docs/transfer/${id}/${kind}.pdf`, `${no.replace(/\//g, '-')}.pdf`);
