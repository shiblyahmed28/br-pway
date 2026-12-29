import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import { downloadFile } from './imports';
import type { PaperReversal } from './brReversal';
import type { Page } from './paged';

/** Typed client for the BR physical audit endpoints (docs/API.md, prompt 4.7). */
export interface AuditHead {
  id: string;
  ref_no: string;
  office: string;
  pool: string;
  team: string;
  stage: string;
  started_at: string;
  submitted_at: string | null;
  note: string;
  /** The count changed the stock (a count without a difference does not). */
  adjusted: boolean;
  /** Papers whose hold ended: less was found than was held for them. */
  released: { type: string; id: string; number: string; item_code: string }[];
  reversal?: PaperReversal | null;
  lines_count: number;
  difference_count: number;
}
export interface AuditLineRow {
  id: string;
  item: string;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  pool: string;
  grade: string;
  system: string;
  counted: string | null;
  difference: string | null;
  reason: string;
  moved: boolean;
  current: string | null;
}
export interface AuditDoc extends AuditHead {
  moved_count: number;
  lines: AuditLineRow[];
}
export interface CountInput {
  line?: string;
  item?: string;
  pool?: string;
  grade?: string;
  counted: string | null;
  reason?: string;
}

const BASE = '/api/v1/br/audits';
const KEY = ['br-audit'];

export const useAudits = () =>
  useQuery({
    queryKey: [...KEY, 'list'],
    queryFn: () => apiFetch<Page<AuditHead>>(`${BASE}/`, { query: { page_size: 100 } }),
  });
export const useAudit = (id: string | undefined) =>
  useQuery({
    queryKey: [...KEY, 'one', id],
    queryFn: () => apiFetch<AuditDoc>(`${BASE}/${id}/`),
    enabled: Boolean(id),
  });

function useAct<T>(path: (arg: T) => string, body: (arg: T) => unknown) {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (arg: T) => apiFetch<AuditDoc>(path(arg), { method: 'POST', body: body(arg) }),
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}
export const useStartAudit = () =>
  useAct<{ office: string; pool?: string; team?: string }>(
    () => `${BASE}/`,
    (b) => b,
  );
export const useSaveCounts = () =>
  useAct<{ id: string; lines: CountInput[] }>(
    (a) => `${BASE}/${a.id}/counts/`,
    (a) => ({ lines: a.lines }),
  );
export const useSubmitAudit = () =>
  useAct<string>(
    (id) => `${BASE}/${id}/submit/`,
    () => undefined,
  );
export const useCancelAudit = () =>
  useAct<string>(
    (id) => `${BASE}/${id}/cancel/`,
    () => undefined,
  );

export const downloadCountSheet = (id: string, ref: string) =>
  downloadFile(`${BASE}/${id}/sheet/`, `${ref.replace(/\//g, '-')}.pdf`);
