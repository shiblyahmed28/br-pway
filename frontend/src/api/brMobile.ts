import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import { newIdempotencyKey } from './idempotency';
import type { ReqRow, ReqState } from './brRequisitions';

/** Typed client of the phone app endpoints (docs/API.md, prompt 9.2). */
const BASE = '/api/v1/br';

/** READY: something can be collected now. COLLECTED: everything handed out so far was collected. */
export type Handing = '' | 'READY' | 'COLLECTED';

export interface MobileReq extends ReqRow {
  handing: Handing;
  items_bn: string[];
  items_en: string[];
  created_at: string;
}

export interface MobileHome {
  person: {
    name_bn: string;
    name_en: string;
    designation_bn: string;
    designation_en: string;
  } | null;
  office: { key: string; name_bn: string; name_en: string; phone: string };
  gang: {
    number: string;
    section_bn: string;
    section_en: string;
    km_from: string | null;
    km_to: string | null;
    mates: number;
    keymen: number;
    waymen: number;
  } | null;
  ready: MobileReq[];
  active: number;
}

export type StockLevel = 'IN' | 'LOW' | 'OUT';

export interface MobileItem {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
  uom: string;
  ft_in: boolean;
  group: string;
  level: StockLevel;
  /** Only when `br.mobile.show_qty` is on. */
  qty: string | null;
}

export interface MobileForm {
  office: string;
  gang: string;
  me: string;
  work_types: { id: string; name_bn: string; name_en: string }[];
  line_sides: string[];
  collectors: {
    id: string;
    name_bn: string;
    name_en: string;
    designation_bn: string;
    designation_en: string;
    reachable: boolean;
  }[];
  groups: { code: string; name_bn: string; name_en: string }[];
}

export interface Returnable {
  requisition: string;
  number: string;
  line_no: number;
  item_name_bn: string;
  item_name_en: string;
  uom: string;
  ft_in: boolean;
  issued: string;
  can_return: string;
}

export interface ReturnRequest {
  id: string;
  requisition: string;
  number: string;
  line_no: number;
  item_name_bn: string;
  item_name_en: string;
  uom: string;
  qty: string;
  reason: string;
  state: 'WAITING' | 'ACCEPTED' | 'REFUSED';
  comment: string;
  at: string;
}

export interface MobileReqDoc {
  id: string;
  number: string;
  state: ReqState;
  handing: Handing;
  submitted_at: string | null;
  decision_comment: string;
  office_name_bn: string;
  office_name_en: string;
  office_phone: string;
  requester_bn: string;
  requester_en: string;
  gang: string;
  can_approve: boolean;
  /** Wrote it, so may change it after it was sent back, or withdraw it. */
  is_writer: boolean;
  collector: { id: string } | null;
  work: {
    work_type: string | null;
    work_type_bn: string;
    work_type_en: string;
    line_side: string[];
    km_from: number | string | null;
    km_to: number | string | null;
    description: string;
  };
  lines: {
    line_no: number;
    item: string;
    item_code: string;
    ft_in: boolean;
    item_name_bn: string;
    item_name_en: string;
    uom: string;
    asked: number | string;
    approved: number | string;
    issued: number | string;
    free: number | string | null;
  }[];
  issues: {
    id: string;
    challan_no: string;
    ready_at: string | null;
    collected_at: string | null;
    reversed: boolean;
  }[];
  timeline: { at: string; action: string }[];
  return_requests: {
    id: string;
    line_no: number;
    qty: string;
    state: ReturnRequest['state'];
    comment: string;
  }[];
}

const quiet = { silent: true } as const; // the page shows the reason itself

export const useMobileHome = (enabled = true) =>
  useQuery({
    queryKey: ['br-m', 'home'],
    enabled,
    queryFn: () => apiFetch<MobileHome>(`${BASE}/m/home/`),
  });

export const useMobileItems = (q: string, group: string, page: number) =>
  useQuery({
    queryKey: ['br-m', 'items', q, group, page],
    placeholderData: (before) => before,
    queryFn: () =>
      apiFetch<{ results: MobileItem[]; more: boolean }>(`${BASE}/m/items/`, {
        query: { q: q || undefined, group: group || undefined, page },
      }),
  });

export const useMobileForm = () =>
  useQuery({
    queryKey: ['br-m', 'form'],
    staleTime: 5 * 60_000,
    queryFn: () => apiFetch<MobileForm>(`${BASE}/m/form/`),
  });

export type MobileTab = 'active' | 'finished' | 'closed';

export const useMyRequests = (tab: MobileTab) =>
  useQuery({
    queryKey: ['br-req', 'mine', tab],
    queryFn: () =>
      apiFetch<{ results: MobileReq[]; counts: Record<string, number> }>(`${BASE}/requisitions/`, {
        query: { tab, mine: '1', page_size: 30 },
      }),
  });

export const useMobileReq = (id: string) =>
  useQuery({
    queryKey: ['br-req', 'doc', id],
    queryFn: () => apiFetch<MobileReqDoc>(`${BASE}/requisitions/${id}/`),
  });

export interface NewRequest {
  office: string;
  via: 'APP';
  gang: string;
  requester: string;
  collector: string;
  work: {
    work_type: string;
    line_side: string[];
    km_from: string;
    km_to: string;
    description: string;
  };
  lines: { item: string; qty: string }[];
}

/** One key for one press of Send. The same content again, after an answer that got lost, keeps its key, so the server
 *  gives back what it already made in place of a double. It is kept for the tab, so leaving the page or loading it
 *  again does not lose it. */
function sendKey(slot: string) {
  const place = `br-m-send:${slot}`;
  return {
    of: (content: unknown): string => {
      const text = JSON.stringify(content);
      const kept = sessionStorage.getItem(place);
      if (kept !== null) {
        const last = JSON.parse(kept) as { content: string; key: string };
        if (last.content === text) return last.key;
      }
      const key = newIdempotencyKey();
      sessionStorage.setItem(place, JSON.stringify({ content: text, key }));
      return key;
    },
    forget: () => {
      sessionStorage.removeItem(place);
    },
  };
}
const requestKey = sendKey('request');
const returnKey = sendKey('return');

/** What may be changed on a request that was sent back; who asked, and for which store, stays as it was. */
export type ChangedRequest = Pick<NewRequest, 'collector' | 'work' | 'lines'>;

/** Write and send in one step on the server: both happen or neither. With `id` a request that was sent back is
 *  changed and sent again. */
export function useSendRequest() {
  const client = useQueryClient();
  return useMutation({
    meta: quiet,
    mutationFn: ({ id, body }: { id?: string; body: NewRequest | ChangedRequest }) =>
      apiFetch<MobileReqDoc>(`${BASE}/requisitions/${id ? `${id}/` : ''}`, {
        method: id ? 'PATCH' : 'POST',
        body: { ...body, send: true, client_key: requestKey.of({ id, body }) },
      }),
    onSuccess: async () => {
      requestKey.forget();
      await client.invalidateQueries({ queryKey: ['br-m'] });
      await client.invalidateQueries({ queryKey: ['br-req'] });
    },
  });
}

export const useReturnable = () =>
  useQuery({
    queryKey: ['br-m', 'returnable'],
    queryFn: () => apiFetch<{ results: Returnable[] }>(`${BASE}/m/returnable/`),
  });

export function useAskReturn() {
  const client = useQueryClient();
  return useMutation({
    meta: quiet,
    mutationFn: ({
      requisition,
      ...body
    }: {
      requisition: string;
      line_no: number;
      qty: string;
      reason: string;
    }) =>
      apiFetch<ReturnRequest>(`${BASE}/requisitions/${requisition}/return-request/`, {
        method: 'POST',
        body: { ...body, client_key: returnKey.of({ requisition, body }) },
      }),
    onSuccess: async () => {
      returnKey.forget();
      await client.invalidateQueries({ queryKey: ['br-m'] });
      await client.invalidateQueries({ queryKey: ['br-req'] });
    },
  });
}

/** Unused items that requesters want to bring back, waiting for the store. */
export const useReturnRequests = (enabled = true) =>
  useQuery({
    queryKey: ['br-return-requests'],
    enabled,
    meta: quiet,
    queryFn: () =>
      apiFetch<{ results: ReturnRequest[] }>(`${BASE}/return-requests/`, {
        query: { state: 'WAITING', page_size: 100 },
      }),
  });

export function useAnswerReturn() {
  const client = useQueryClient();
  return useMutation({
    meta: quiet,
    mutationFn: (v: { id: string } & ({ grade: string } | { comment: string })) => {
      const { id, ...body } = v;
      const step = 'grade' in body ? 'accept' : 'refuse';
      return apiFetch<ReturnRequest>(`${BASE}/return-requests/${id}/${step}/`, {
        method: 'POST',
        body,
      });
    },
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ['br-return-requests'] });
      await client.invalidateQueries({ queryKey: ['br-req'] });
    },
  });
}
