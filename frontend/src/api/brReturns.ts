import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiBlob, apiFetch } from './client';
import { downloadFile } from './imports';
import type { Page } from './paged';

/** Typed client for the B.R.E/1730 monthly return workflow (docs/API.md, prompt 6.3). */
export type ReturnStatus =
  'DRAFT' | 'CHECKED' | 'SUBMITTED' | 'LOCKED' | 'NOT_SUBMITTED' | 'REOPEN_REQUESTED' | 'REOPENED';

export interface Recipient {
  user: string;
  name_bn: string;
  name_en: string;
}
export interface ReturnRow {
  id: string;
  office: string;
  office_code: string;
  office_name_bn: string;
  office_name_en: string;
  year: number;
  month: number;
  status: ReturnStatus;
  due_on: string;
  was_late: boolean;
  checked_by_bn: string;
  checked_by_en: string;
  checked_at: string | null;
  submitted_by_bn: string;
  submitted_by_en: string;
  submitted_at: string | null;
  locked_at: string | null;
  sent_at: string | null;
  sent_to: Recipient[];
  reopen_reason: string;
  reopen_count: number;
  memo_no: string;
}
/** An issue or receipt of the month that still waits: not in the figures, and not in the way of the submit. */
export interface WaitingPaper {
  id: string;
  kind: 'ISSUE' | 'RECEIPT';
  number: string;
  /** Who gets the items, or where they came from: a paper that waits often has no number yet. */
  who_bn: string;
  who_en: string;
  real_date: string;
  stage: 'WAITING_INCHARGE' | 'WAITING_TIER' | 'READY';
  /** Where this person can go on with it; empty when there is no page for them. */
  link: string;
}
/** One submit of the month with its files as they were sent; the newest first. */
export interface ReturnVersion {
  number: number;
  memo_no: string;
  was_late: boolean;
  submitted_by_bn: string;
  submitted_by_en: string;
  submitted_at: string | null;
  sent_to: Recipient[];
  reopened_by_bn: string;
  reopened_by_en: string;
  reopened_at: string | null;
  reopen_reason: string;
}
export interface ReturnDetail extends ReturnRow {
  pools: { code: string; name_bn: string; name_en: string; rows: number }[];
  will_send_to: Recipient[];
  waiting: WaitingPaper[];
  versions: ReturnVersion[];
  /** The keeper checks; the In-Charge only in a store without a keeper. */
  may_check: boolean;
}

const BASE = '/api/v1/br/monthly-returns';
const KEY = ['br-returns'];

export interface ReturnFilters {
  status?: string;
  office?: string;
  month?: string;
}
export const useReturns = (filters: ReturnFilters = {}) =>
  useQuery({
    queryKey: [...KEY, 'list', filters],
    queryFn: () =>
      apiFetch<Page<ReturnRow>>(`${BASE}/`, {
        query: {
          page_size: 100,
          status: filters.status || undefined,
          office: filters.office || undefined,
          month: filters.month || undefined,
        },
      }),
  });
export const useReturn = (id: string | undefined) =>
  useQuery({
    queryKey: [...KEY, 'one', id],
    enabled: Boolean(id),
    queryFn: () => apiFetch<ReturnDetail>(`${BASE}/${id}/`),
  });

function useStep(step: 'check' | 'submit' | 'remind' | 'reopen' | 'answer') {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: ({
      id,
      reason,
      action,
      comment,
    }: {
      id: string;
      reason?: string;
      action?: 'APPROVE' | 'REJECT';
      comment?: string;
    }) =>
      apiFetch<ReturnDetail>(`${BASE}/${id}/${step}/`, {
        method: 'POST',
        body: step === 'reopen' ? { reason } : step === 'answer' ? { action, comment } : {},
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}
export const useCheckReturn = () => useStep('check');
export const useSubmitReturn = () => useStep('submit');
export const useRemindReturn = () => useStep('remind');
export const useReopenReturn = () => useStep('reopen');
export const useAnswerReturn = () => useStep('answer');

/** The paper as PDF: the whole return, or with `pool` one category of it. */
export const returnPdf = (id: string, pool = '') =>
  apiBlob(`${BASE}/${id}/file/?fmt=pdf${pool ? `&pool=${encodeURIComponent(pool)}` : ''}`);
/** The whole return as a file; with `version` as it was sent at that submit. */
export const downloadReturn = (id: string, fmt: 'pdf' | 'xlsx', name: string, version?: number) =>
  downloadFile(
    `${BASE}/${id}/file/?fmt=${fmt}${version ? `&version=${version}` : ''}`,
    `${name}${version && version > 1 ? `-v${version}` : ''}.${fmt}`,
  );
