import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch, apiUpload } from './client';
import { downloadFile } from './imports';
import type { PaperReversal } from './brReversal';

/** Typed client for the BR stock in endpoints (docs/API.md, prompt 4.4). */
const BASE = '/api/v1/br/stock-in';

export type ReceiptKind =
  'AGAINST_PR' | 'PROJECT' | 'CONTRACT' | 'SECTION_REHAB' | 'RECOVERED' | 'DIRECT';

export interface SourceBatchRef {
  id: string;
  kind: string;
  title_bn: string;
  reference_no: string;
  date: string | null;
}

export interface SourceBatch extends SourceBatchRef {
  is_active: boolean;
  receipts: number;
}

export interface RecoveryIssue {
  id: string;
  challan_no: string;
  receiver_name_bn: string;
  receiver_name_en: string;
  /** As entered on the issue; null: as much old as new was handed out. */
  expected: string | null;
  issued: string | null;
  unused: string;
  sh: string;
  us: string;
  received: string;
  /** Null when it cannot be said (items in different units). */
  open: string | null;
  gang: string | null;
  lines: {
    item_code: string;
    item_name_bn: string;
    item_name_en: string;
    qty: string;
    uom: string;
  }[];
}

export interface InLookup {
  batches: SourceBatchRef[];
  issues: RecoveryIssue[];
  /** The kinds that need a unit rate, and those that need a paper. */
  rate_kinds: ReceiptKind[];
  paper_kinds: ReceiptKind[];
  /** Who approves a paper of the caller, by kind and in this order; nobody: it is posted at once. */
  approvers: Record<ReceiptKind, ('incharge' | 'subdiv')[]>;
  /** An entry more days late than this needs a reason. */
  late_reason_days: number;
}

export interface ReceivableItem {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
  uom: string;
  ft_in: boolean;
}

export interface ReceiptInput {
  office: string;
  kind: ReceiptKind;
  header: {
    received_on: string;
    late_reason?: string;
    from_whom: string;
    voucher_no: string;
    pr_ref?: string;
    issue?: string;
    source?: { id?: string; title_bn?: string; reference_no?: string; date?: string };
  };
  lines: { item: string; pool: string; grade: string; qty: string; rate: string }[];
}

export type ReceiptStage =
  'DRAFT' | 'WAITING_INCHARGE' | 'POSTED' | 'REVERSED' | 'REJECTED' | 'CANCELLED';

export interface ReceiptDoc {
  id: string;
  stage: ReceiptStage;
  kind: ReceiptKind;
  number: string;
  note: string;
  total: string;
  papers_required: boolean;
  attachments: { id: string; name: string; size: number }[];
}

export const useInLookup = (office: string | undefined) =>
  useQuery({
    queryKey: ['br-in', 'lookup', office],
    enabled: Boolean(office),
    queryFn: () => apiFetch<InLookup>(`${BASE}/lookup/`, { query: { office } }),
  });

export const useReceivableItems = (office: string | undefined, q: string) =>
  useQuery({
    queryKey: ['br-in', 'items', office, q],
    enabled: Boolean(office),
    queryFn: () => apiFetch<ReceivableItem[]>(`${BASE}/items/`, { query: { office, q } }),
  });

/** Every source (project, contract, section) of a store, the finished ones too. */
export const useSourceBatches = (office: string | undefined) =>
  useQuery({
    queryKey: ['br-in', 'batches', office],
    enabled: Boolean(office),
    queryFn: () => apiFetch<{ results: SourceBatch[] }>(`${BASE}/batches/`, { query: { office } }),
  });

export function useSaveSourceBatch() {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true },
    mutationFn: ({
      id,
      ...body
    }: {
      id: string;
      title_bn?: string;
      reference_no?: string;
      date?: string | null;
      is_active?: boolean;
    }) => apiFetch(`${BASE}/batches/${id}/`, { method: 'PATCH', body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-in'] }),
  });
}

/** The Store In-Charge stops waiting for the material of an issue. */
export function useCloseRecovery() {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true },
    mutationFn: (v: { id: string; reason: string }) =>
      apiFetch(`/api/v1/br/direct-out/${v.id}/close-recovery/`, {
        method: 'POST',
        body: { reason: v.reason },
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-in'] }),
  });
}

async function attach(id: string, files: File[]) {
  for (const file of files) {
    const form = new FormData();
    form.append('owner_type', 'br_store.stockin');
    form.append('owner_id', id);
    form.append('file', file);
    await apiUpload('/api/v1/attachments/', form);
  }
}

export function useCancelReceipt() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiFetch(`${BASE}/${id}/cancel/`, { method: 'POST' }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-in'] }),
  });
}

/** Make the draft, attach the papers (the server checks they are there), then send it on. A failed send leaves
 *  the draft so the keeper can fix it and send again. */
export function useSendReceipt() {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: async (v: { input: ReceiptInput; files: File[]; paper?: string }) => {
      if (v.paper) {
        // a receipt that was sent back: the same one is changed, and stays when the send fails
        await apiFetch(`${BASE}/${v.paper}/`, { method: 'PATCH', body: v.input });
        await attach(v.paper, v.files);
        return apiFetch<ReceiptDoc>(`${BASE}/${v.paper}/submit/`, { method: 'POST' });
      }
      const made = await apiFetch<ReceiptDoc>(`${BASE}/`, { method: 'POST', body: v.input });
      try {
        await attach(made.id, v.files);
        return await apiFetch<ReceiptDoc>(`${BASE}/${made.id}/submit/`, { method: 'POST' });
      } catch (error) {
        await apiFetch(`${BASE}/${made.id}/cancel/`, { method: 'POST' }).catch(() => undefined);
        throw error;
      }
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-in'] }),
  });
}

export interface ReceiptRow {
  id: string;
  stage: ReceiptStage;
  kind: ReceiptKind;
  office: string;
  number: string;
  received_on: string;
  late_reason: string;
  /** Set when it counts in a later month than it was received in. */
  late_remark: { bn: string; en: string };
  from_whom: string;
  voucher_no: string;
  note: string;
  reversal?: PaperReversal | null;
}

export interface ReceiptFull extends ReceiptRow {
  pr_ref: string;
  source: { id: string; title_bn: string } | null;
  issue: { id: string; challan_no: string } | null;
  total: string;
  lines: {
    line_no: number;
    item: string;
    item_code: string;
    item_name_bn: string;
    item_name_en: string;
    pool: string;
    grade: string;
    qty: string;
    uom: string;
    rate: string | null;
  }[];
  attachments: { id: string; name: string; size: number }[];
}

/** The receipts of the stores the person may receive into (newest first). */
export const useReceipts = (stage: string | undefined) =>
  useQuery({
    queryKey: ['br-in', 'list', stage],
    queryFn: () =>
      apiFetch<{ results: ReceiptRow[] }>(`${BASE}/`, {
        query: { page_size: 100, ...(stage ? { stage } : {}) },
      }),
  });

export const useReceipt = (id: string | undefined) =>
  useQuery({
    queryKey: ['br-in', 'one', id],
    enabled: Boolean(id),
    queryFn: () => apiFetch<ReceiptFull>(`${BASE}/${id}/`),
  });

/** The Bangla receipt of a posted stock in, as a PDF (core's print route, D-BR-056). */
export const printReceipt = (id: string, no: string) =>
  downloadFile(
    `/api/v1/documents/stock_in/${id}/print/receipt/`,
    `receipt-${no.replace(/\//g, '-')}.pdf`,
  );
