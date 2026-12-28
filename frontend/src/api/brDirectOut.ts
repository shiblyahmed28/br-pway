import type { LimitCheck } from './brLimits';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { downloadFile } from './imports';
import { apiFetch } from './client';
import type { PaperReversal } from './brReversal';

/** Typed client for the BR direct stock out endpoints (docs/API.md, prompts 4.2 and 4.3). */
const BASE = '/api/v1/br/direct-out';

export interface StoreRef {
  key: string;
  name_bn: string;
  name_en: string;
}

export interface Person {
  id: string;
  name_bn: string;
  name_en: string;
  mobile: string;
  designation_bn: string;
  designation_en: string;
}

export interface GangRef {
  id: string;
  number: string;
  section_bn: string;
  section_en: string;
  km_from: string | null;
  km_to: string | null;
  members: Person[];
}

export interface WorkTypeRef {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
}

export interface Lookup {
  gangs: GangRef[];
  employees: Person[];
  work_types: WorkTypeRef[];
  /** Who answers before the issue: nobody, the AEN/SAEN above the limit, or the AEN/SAEN always. */
  approval: 'never' | 'above_limit' | 'always';
  /** The caller is the In-Charge of the store now (or acts for them). */
  in_charge: boolean;
  otp_required: boolean;
  /** An entry more days late than this needs a reason. */
  late_reason_days: number;
}

export interface StockPlace {
  pool: string;
  grade: string;
  available: string;
}

export interface StockItem {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
  uom: string;
  ft_in: boolean;
  stock: StockPlace[];
}

export interface DirectOutInput {
  office: string;
  receiver: { kind: string; employee?: string };
  request_via: string;
  /** The day the material left the store; left out: today. */
  real_date?: string;
  /** Why it is entered so late. */
  late_reason?: string;
  work: {
    work_type: string;
    line_side: string[];
    km_from: string;
    km_to: string;
    description: string;
    expects_recovery: boolean;
    expected_recovery_qty: string;
  };
  lines: { item: string; pool: string; grade: string; qty: string }[];
}

export type Stage =
  | 'DRAFT'
  | 'WAITING_INCHARGE'
  | 'WAITING_TIER'
  | 'READY'
  | 'POSTED'
  | 'REVERSED'
  | 'REJECTED'
  | 'CANCELLED';

export interface LineCheck extends LimitCheck {
  line_no: number;
}

export interface DirectOutDoc {
  returns?: {
    id: string;
    item_code: string;
    qty: string;
    grade: string;
    reason: string;
    reversal: PaperReversal | null;
  }[];
  id: string;
  stage: Stage;
  office: string;
  challan_no: string;
  note: string;
  children: string[];
  split_parent: string | null;
  checks: LineCheck[];
  lines: {
    line_no: number;
    item: string;
    item_code: string;
    qty: string;
    pool: string;
    grade: string;
  }[];
}

export interface OtpAsk {
  otp_required: boolean;
  challenges?: Record<string, { challenge_id: string; channel: string; masked_target: string }>;
}

export type Codes = Record<string, { challenge_id: string; code: string }>;

export const useStores = (enabled = true) =>
  useQuery({
    enabled,
    queryKey: ['br-out', 'stores'],
    queryFn: () => apiFetch<StoreRef[]>(`${BASE}/stores/`),
  });

export const useReceiveStores = () =>
  useQuery({
    queryKey: ['br-in', 'stores'],
    queryFn: () => apiFetch<StoreRef[]>('/api/v1/br/stock-in/stores/'),
  });

export const useLookup = (office: string | undefined) =>
  useQuery({
    queryKey: ['br-out', 'lookup', office],
    enabled: Boolean(office),
    queryFn: () => apiFetch<Lookup>(`${BASE}/lookup/`, { query: { office } }),
  });

export const useStock = (office: string | undefined, q: string) =>
  useQuery({
    queryKey: ['br-out', 'stock', office, q],
    enabled: Boolean(office),
    queryFn: () => apiFetch<StockItem[]>(`${BASE}/stock/`, { query: { office, q } }),
  });

/** One send: make the draft, send it on. The draft is made again if the keeper changed it after a failed attempt. */
export function useSendDirectOut() {
  const client = useQueryClient();
  return useMutation({
    onSettled: () => client.invalidateQueries({ queryKey: ['br-out', 'open'] }),
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: async ({ input, paper }: { input: DirectOutInput; paper?: string }) => {
      if (paper) {
        // a paper that was sent back: the same one is changed, and stays when the send fails
        await apiFetch(`${BASE}/${paper}/`, { method: 'PATCH', body: input });
        return apiFetch<DirectOutDoc>(`${BASE}/${paper}/submit/`, { method: 'POST' });
      }
      const made = await apiFetch<DirectOutDoc>(`${BASE}/`, { method: 'POST', body: input });
      try {
        return await apiFetch<DirectOutDoc>(`${BASE}/${made.id}/submit/`, { method: 'POST' });
      } catch (error) {
        await apiFetch(`${BASE}/${made.id}/cancel/`, { method: 'POST' }).catch(() => undefined);
        throw error;
      }
    },
  });
}

export interface OpenIssue {
  id: string;
  stage: Stage;
  receiver_name_bn: string;
  receiver_name_en: string;
  created_at: string;
  note: string;
  items: { code: string; name_bn: string; name_en: string; qty: string; uom: string }[];
}

/** One paper with everything the form asks, to correct it. */
export interface DirectOutFull extends DirectOutDoc {
  receiver_kind: 'GANG_MEMBER' | 'EMPLOYEE' | 'OFFICE_USE';
  request_via: 'PHONE' | 'IN_PERSON' | 'APP';
  employee: string | null;
  gang: string | null;
  work_type: string; // the code
  line_side: string[];
  km_from: string | null;
  km_to: string | null;
  work_desc_bn: string;
  expects_recovery: boolean;
  expected_recovery_qty: string | null;
  real_date: string;
  late_reason: string;
  lines: (DirectOutDoc['lines'][number] & {
    item_name_bn: string;
    item_name_en: string;
    uom: string;
  })[];
}

export const fetchDirectOut = (id: string) => apiFetch<DirectOutFull>(`${BASE}/${id}/`);
export const fetchStock = (office: string, q: string) =>
  apiFetch<StockItem[]>(`${BASE}/stock/`, { query: { office, q } });

/** Issues that are not finished: sent back, waiting for an answer, or approved and ready to hand over. */
export const useOpenIssues = (office: string) =>
  useQuery({
    queryKey: ['br-out', 'open', office],
    queryFn: () =>
      apiFetch<{ results: OpenIssue[] }>(`${BASE}/`, {
        query: { office, stage: 'DRAFT,READY,WAITING_INCHARGE,WAITING_TIER', page_size: 50 },
      }),
  });

export const useDirectOut = (id: string | undefined) =>
  useQuery({
    queryKey: ['br-out', 'doc', id],
    enabled: Boolean(id),
    queryFn: () => apiFetch<DirectOutDoc>(`${BASE}/${id}/`),
  });

export const useAskOtp = () =>
  useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (id: string) => apiFetch<OtpAsk>(`${BASE}/${id}/otp/`, { method: 'POST' }),
  });

export function useConfirmOut() {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (v: { id: string; codes: Codes }) =>
      apiFetch<DirectOutDoc>(`${BASE}/${v.id}/confirm/`, {
        method: 'POST',
        body: { codes: v.codes },
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-out'] }),
  });
}

export function useCancelOut() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiFetch(`${BASE}/${id}/cancel/`, { method: 'POST' }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-out', 'open'] }),
  });
}

/** The In-Charge says "not my instruction": the paper is cancelled and its writer is told. */
export function useDenyOut() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiFetch(`${BASE}/${id}/deny/`, { method: 'POST' }),
    onSettled: () => client.invalidateQueries({ queryKey: ['br-out', 'open'] }),
  });
}

/** The Bangla challan of a posted issue, as a PDF download (`id` is the issue document). */
export const printIssueChallan = (id: string, no: string) =>
  downloadFile(`/api/v1/br/docs/issue/${id}/challan.pdf`, `${no.replace(/\//g, '-')}.pdf`);

export interface PostedIssue {
  id: string;
  reversal?: PaperReversal | null;
  challan_no: string;
  receiver_name_bn: string;
  receiver_name_en: string;
}

/** Posted issues of the stores the person works in (the list the Returns screen picks a challan from). */
export const usePostedIssues = () =>
  useQuery({
    queryKey: ['br-out', 'posted'],
    queryFn: () => apiFetch<{ results: PostedIssue[] }>(`${BASE}/?stage=POSTED`),
  });

/** POST /br/direct-out/{id}/return/: unused material back from a direct stock out (D-BR-054). */
export const useReturnToIssue = () => {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: ({
      id,
      ...body
    }: {
      id: string;
      item: string;
      qty: string;
      grade: string;
      reason: string;
    }) => apiFetch(`${BASE}/${id}/return/`, { method: 'POST', body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-out'] }),
  });
};

/** The caller's unsent form on the server (D-BR-059): `data` is null when there is none. */
export const fetchFormDraft = (key: string) =>
  apiFetch<{ data: unknown; saved_at: string | null }>(`/api/v1/br/form-drafts/${key}/`);
export const putFormDraft = (key: string, data: unknown) =>
  apiFetch(`/api/v1/br/form-drafts/${key}/`, { method: 'PUT', body: { data } });
export const deleteFormDraft = (key: string) =>
  apiFetch(`/api/v1/br/form-drafts/${key}/`, { method: 'DELETE' });
