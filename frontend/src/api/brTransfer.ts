import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { downloadFile } from './imports';
import { apiFetch } from './client';
import type { Codes, OtpAsk } from './brDirectOut';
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
  uom_bn: string;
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
  /** The office the request waits for, and the posts that answer there. */
  asked?: (OfficeRef & { posts: string[] }) | null;
  /** Where this person may send the request on to; empty when it is not theirs to send on. */
  next?: OfficeRef | null;
  lines: RequestLine[];
}
export interface Inspection {
  status: string;
  result: string;
  report: string;
  reported_by: string;
  team: string[];
  papers?: { id: string; name: string }[];
}
export interface OrderLine {
  id: string;
  line_no: number;
  item: string;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  uom: string;
  pool: string;
  grade: string;
  qty: number;
  accepted_qty: number | null;
  qty_received: number | null;
  qty_damaged: number;
  qty_short: number;
  qty_returned: number;
  reason: string;
}
export interface TransferOrder {
  id: string;
  stage: string;
  source: OfficeRef;
  destination: OfficeRef;
  resolver_office: OfficeRef;
  number: string;
  lines: OrderLine[];
  order_no: string;
  challan_no: string;
  gate_pass_no: string;
  inspection_required: boolean;
  carrier: { id: string; name_bn: string; name_en: string } | null;
  ordered_by_role: string;
  created_at: string;
  dispatched_at: string | null;
  received_at: string | null;
  request: string | null;
  closed_by_paper?: boolean;
  order_text_bn?: string;
  /** Everybody who sent the request on, and who ordered. */
  officers_bn?: string;
  /** The receiving store is not live: the signed challan closes the transfer. */
  closes_by_paper?: boolean;
  papers?: { id: string; name: string }[];
  note?: string;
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
  /** Who orders from this store to the one that needs it, and whether that is this person. */
  orders?: { name_bn: string; name_en: string; posts: string[] } | null;
  may_order?: boolean;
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
  request: string;
  source: string;
  lines: { request_line: string; qty: string; pool?: string }[];
  order_text?: string;
  carrier?: string | null;
  inspection?: boolean;
}

const KEY = ['br-transfer'];

/** A store this person may ask for. `live` false: it has no users yet, so its officer asks. */
export interface AskStore extends OfficeRef {
  live: boolean;
}
export const useAskStores = (enabled = true) =>
  useQuery({
    queryKey: [...KEY, 'stores'],
    enabled,
    queryFn: () => apiFetch<AskStore[]>('/api/v1/br/transfer-stores/'),
  });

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
export const usePassOn = () =>
  useAct<{ id: string }, TransferRequest>(
    (a) => `/api/v1/br/transfer-requests/${a.id}/pass-on/`,
    () => undefined,
  );
export const usePlaceOrder = () =>
  useAct<OrderInput>(
    () => '/api/v1/br/transfer-orders/',
    (b) => b,
  );
const useStep = <T extends { id: string }, R = TransferOrder>(name: string) =>
  useAct<T, R>(
    (a) => `/api/v1/br/transfer-orders/${a.id}/${name}/`,
    (a) => {
      const rest: Record<string, unknown> = { ...a };
      delete rest.id;
      return Object.keys(rest).length ? rest : undefined;
    },
  );
/** The items are ready: the code goes to the SSAE of the sending store. */
export const useReady = () => useStep<{ id: string; carrier: string }, OtpAsk>('otp');
export const useDispatch = () => useStep<{ id: string; codes: Codes }>('dispatch');
export const useDeny = () => useStep<{ id: string }>('deny');
export const useClosePaper = () => useStep<{ id: string }>('close-paper');
export interface CountedLine {
  line: string;
  qty_good: string;
  qty_damaged: string;
  reason: string;
}
export const useReceive = () => useStep<{ id: string; lines: CountedLine[] }>('receive');
export const useRecount = () =>
  useStep<{ id: string; reason: string; lines: { line: string; qty_found: string }[] }>('recount');
export const useCancelOrder = () => useStep<{ id: string }>('cancel');
export const useAssignTeam = () => useStep<{ id: string; team: string[] }>('inspection/team');
export const useSubmitReport = () =>
  useStep<{
    id: string;
    result: string;
    report: string;
    lines?: { line: string; accepted_qty: string }[];
  }>('inspection/report');
export const useApproveReport = () => useStep<{ id: string }>('inspection/approve');

/** The Bangla challan or gate pass of a dispatched transfer, as a PDF download. */
export const printPaper = (id: string, kind: 'challan' | 'gate-pass', no: string) =>
  downloadFile(`/api/v1/br/docs/transfer/${id}/${kind}.pdf`, `${no.replace(/\//g, '-')}.pdf`);
