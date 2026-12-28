import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import { downloadFile } from './imports';
import type { LimitCheck } from './brLimits';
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
  free: number | null;
  short: boolean;
  /** Asked and neither handed out nor in the store; null for who may not see quantities. */
  short_qty?: number | null;
  /** While somebody still decides: where the person stands against their limit. */
  limit?: LimitCheck | null;
  entitlement: { allowed: string; used: string; asked: string; period: string; over: boolean }[];
}

export interface ReqIssueRow {
  id: string;
  challan_no: string;
  ready_at: string | null;
  collected_at: string | null;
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
  returns: {
    id: string;
    item_code: string;
    line_no: number;
    qty: number;
    grade: string;
    reason: string;
    reversal: PaperReversal | null;
  }[];
  can_approve: boolean;
  timeline: { at: string; action: string }[];
  collect?: { otp_required: boolean; issue: string; challenge_id?: string; masked_target?: string };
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
  | 'issue'
  | 'ready'
  | 'collect-code'
  | 'collect';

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
    mutationFn: (v: { id: string; line_no: number; qty: string; grade: string; reason: string }) =>
      apiFetch<ReqDoc>(`${BASE}/${v.id}/return/`, {
        method: 'POST',
        body: { line_no: v.line_no, qty: v.qty, grade: v.grade, reason: v.reason },
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-req'] }),
  });
}
