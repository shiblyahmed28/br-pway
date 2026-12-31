import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import { downloadFile } from './imports';
import type { OtpAsk } from './brDirectOut';
import type { LimitCheck } from './brLimits';
import type { ReturnPaper } from './brUnused';
import type { PaperReversal } from './brReversal';
import type { Page } from './paged';

/** The Bangla challan of one handing out (the `BrReqIssue` id), as a PDF download. */
export const printIssueChallan = (id: string, no: string) =>
  downloadFile(`/api/v1/br/docs/issue/${id}/challan.pdf`, `${no.replace(/\//g, '-')}.pdf`);

/** Typed client for the BR requisition endpoints (docs/API.md, prompt 4.5). */
const BASE = '/api/v1/br/requisitions';

export type ReqState =
  | 'DRAFT'
  | 'PENDING_APPROVAL'
  | 'APPROVED'
  | 'PARTIALLY_ISSUED'
  | 'COMPLETED'
  | 'REJECTED'
  | 'CANCELLED'
  | 'EXPIRED';
export type ReqTab = 'pending' | 'to_issue' | 'done' | 'issued' | 'closed' | 'draft';

export interface ReqRow {
  id: string;
  number: string;
  state: ReqState;
  office: string;
  via: 'APP' | 'OFFICE';
  gang: string;
  lines: number;
  requester_bn: string;
  requester_en: string;
  submitted_at: string | null;
}

export interface ReqList extends Page<ReqRow> {
  counts: Record<Exclude<ReqTab, 'issued'>, number>;
}

export interface ReqLine {
  line_no: number;
  item: string;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  uom: string;
  asked: number;
  approved: number;
  issued: number;
  returned: number;
  /** Issued, less what came back and what waits for an answer. */
  can_return: number;
  free: number | null;
  /** The word for who may not see the figure, while somebody still decides. */
  level?: '' | 'IN' | 'LOW' | 'OUT';
  short: boolean;
  /** Asked and neither handed out nor in the store; null for who may not see quantities. */
  short_qty?: number | null;
  /** While somebody still decides: where the person stands against their limit. */
  limit?: LimitCheck | null;
  entitlement: { allowed: string; used: string; asked: string; period: string; over: boolean }[];
}

/** One step of the status line, in the order it happens. */
export interface ReqStatus {
  key: 'sent' | 'incharge' | 'above' | 'ready' | 'issued' | 'cancelled' | 'expired';
  state: 'done' | 'now' | 'next' | 'part' | 'stopped';
  result: '' | 'approved' | 'passed_on' | 'sent_back' | 'rejected';
  at: string | null;
  by_bn: string;
  by_en: string;
  reason: string;
  challan_no?: string;
}

export interface ReqIssueRow {
  id: string;
  challan_no: string;
  reversed: boolean;
  reversal?: PaperReversal | null;
}

export interface ReqDoc extends Omit<ReqRow, 'lines'> {
  purpose: string;
  decision_comment: string;
  collector: { id: string; name_bn: string; name_en: string } | null;
  work: {
    work_type_bn: string;
    work_type_en: string;
    line_side: string[];
    km_from: number | null;
    km_to: number | null;
    description: string;
  };
  lines: ReqLine[];
  issues: ReqIssueRow[];
  returns: ReturnPaper[];
  can_approve: boolean;
  status: ReqStatus[];
  /** What the keeper has put ready, by line number; it waits for the code. */
  ready: { at: string; quantities: Record<string, string> } | null;
  /** The person hands out at this store. */
  can_hand_out: boolean;
  /** The person is the In-Charge of the store now (or acts for them). */
  in_charge: boolean;
  /** Lines above the limit and lines within it go separately: the other requisitions of the same request. */
  split: { id: string; number: string; state: ReqState }[];
  /** The answer to `otp`. */
  otp?: OtpAsk;
  /** The answer to `confirm`: the stock out that was made. */
  made?: { id: string; challan_no: string };
}

export const useReqList = (tab: ReqTab, office?: string) =>
  useQuery({
    queryKey: ['br-req', 'list', tab, office],
    queryFn: () => apiFetch<ReqList>(`${BASE}/`, { query: { tab, office, page_size: 100 } }),
  });

export const useReq = (id: string | undefined) =>
  useQuery({
    queryKey: ['br-req', 'doc', id],
    enabled: Boolean(id),
    queryFn: () => apiFetch<ReqDoc>(`${BASE}/${id}/`),
  });

export interface ReqInput {
  office: string;
  via: 'APP' | 'OFFICE';
  requester: string;
  gang: string;
  work: {
    work_type: string;
    line_side: string[];
    km_from: string;
    km_to: string;
    description: string;
  };
  lines: { item: string; qty: string }[];
}
/** Make a draft requisition; `useReqStep` with `submit` sends it. */
export function useCreateReq() {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (body: ReqInput) => apiFetch<ReqDoc>(`${BASE}/`, { method: 'POST', body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-req'] }),
  });
}

export interface Target {
  id: string;
  name: string;
}
export const useForwardTargets = (id: string | undefined, enabled: boolean) =>
  useQuery({
    queryKey: ['br-req', 'targets', id],
    enabled: Boolean(id) && enabled,
    queryFn: () => apiFetch<Target[]>(`${BASE}/${id}/forward-targets/`),
    meta: { silent: true },
  });

export type ReqStep =
  | 'submit'
  | 'cancel'
  | 'approve'
  | 'send-back'
  | 'reject'
  | 'forward'
  | 'ready'
  | 'otp'
  | 'confirm'
  | 'deny';

/** One move on a requisition; the whole list is read again after it. */
export function useReqStep() {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (v: { id: string; step: ReqStep; body?: Record<string, unknown> }) =>
      apiFetch<ReqDoc>(`${BASE}/${v.id}/${v.step}/`, { method: 'POST', body: v.body ?? {} }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-req'] }),
  });
}

export function useReturnUnused() {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (v: { id: string; line_no: number; qty: string; reason: string }) =>
      apiFetch<ReqDoc>(`${BASE}/${v.id}/return/`, {
        method: 'POST',
        body: { line_no: v.line_no, qty: v.qty, reason: v.reason },
      }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ['br-req'] });
      await client.invalidateQueries({ queryKey: ['br-unused'] });
    },
  });
}
