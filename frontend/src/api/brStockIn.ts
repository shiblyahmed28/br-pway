import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch, apiUpload } from './client';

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

export interface RecoveryIssue {
  id: string;
  challan_no: string;
  receiver_name_bn: string;
  receiver_name_en: string;
  expected: string | null;
  received: string;
}

export interface InLookup {
  batches: SourceBatchRef[];
  issues: RecoveryIssue[];
  rate_required: boolean;
  needs_incharge: boolean;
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
    from_whom: string;
    voucher_no: string;
    pr_ref?: string;
    issue?: string;
    source?: { id?: string; title_bn?: string; reference_no?: string; date?: string };
  };
  lines: { item: string; pool: string; grade: string; qty: string; rate: string }[];
}

export type ReceiptStage = 'DRAFT' | 'WAITING_INCHARGE' | 'POSTED' | 'REJECTED' | 'CANCELLED';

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

/** Make the draft, attach the papers (the server checks they are there), then send it on. A failed send leaves
 *  the draft so the keeper can fix it and send again. */
export function useSendReceipt() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (v: { input: ReceiptInput; files: File[] }) => {
      const made = await apiFetch<ReceiptDoc>(`${BASE}/`, { method: 'POST', body: v.input });
      try {
        for (const file of v.files) {
          const form = new FormData();
          form.append('owner_type', 'br_store.stockin');
          form.append('owner_id', made.id);
          form.append('file', file);
          await apiUpload('/api/v1/attachments/', form);
        }
        return await apiFetch<ReceiptDoc>(`${BASE}/${made.id}/submit/`, { method: 'POST' });
      } catch (error) {
        await apiFetch(`${BASE}/${made.id}/cancel/`, { method: 'POST' }).catch(() => undefined);
        throw error;
      }
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-in'] }),
  });
}
