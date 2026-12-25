import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch, apiUpload } from './client';
import { downloadFile } from './imports';

/** Typed client for the BR opening stock endpoints (docs/API.md, prompt 3.4). Office keys hold a slash and go in the path. */
const BASE = '/api/v1/br/opening';

export type OpeningStatus = 'NONE' | 'DRAFT' | 'SUBMITTED' | 'APPROVED' | 'LOCKED';

export interface OpeningOffice {
  office: string;
  name_bn: string;
  name_en: string;
  status: OpeningStatus;
  lines: number;
  locked_at: string | null;
}

export interface OpeningLine {
  item: string;
  item_code: string;
  pool: string;
  grade: string;
  qty: string;
  unit_rate: string | null;
}

export interface OpeningApproval {
  status: string;
  current_step: number;
  steps: { resolver: string; approvers: number }[];
  waiting_on_me: boolean;
}

export interface OpeningDetail {
  id: string | null;
  office: string;
  office_name_bn: string;
  office_name_en: string;
  status: OpeningStatus;
  version: number;
  lines: OpeningLine[];
  approval: OpeningApproval | null;
  send_back_note: string;
  submitted_at: string | null;
  approved_at: string | null;
  locked_at: string | null;
  core_document_id: string | null;
  can_enter: boolean;
  can_approve: boolean;
}

export interface GridItem {
  id: string;
  code: string;
  name_bn: string;
  name_en: string;
  unit: string;
  ft_in: boolean;
  pools: string[];
}

export interface OpeningGrid {
  progress: { filled: number; total: number };
  count: number;
  results: GridItem[];
}

export interface LineInput {
  item: string;
  pool: string;
  grade: string;
  qty: string | null;
  unit_rate?: string | null;
}

export interface ImportError {
  row: number | null;
  field: string;
  code: string;
  message: string;
  message_bn: string;
}

export interface ImportReport {
  rows: number;
  filled: number;
  errors: ImportError[];
  saved: boolean;
}

const KEY = ['br-opening'] as const;
const at = (office: string) => `${BASE}/${office}`;

export const useOpeningOffices = () =>
  useQuery({ queryKey: [...KEY, 'list'], queryFn: () => apiFetch<OpeningOffice[]>(`${BASE}/`) });

export const useOpening = (office: string | undefined) =>
  useQuery({
    queryKey: [...KEY, 'detail', office],
    enabled: Boolean(office),
    queryFn: () => apiFetch<OpeningDetail>(`${at(office ?? '')}/`),
  });

export const useOpeningGrid = (office: string | undefined, q: string, pool: string, page: number) =>
  useQuery({
    queryKey: [...KEY, 'grid', office, q, pool, page],
    enabled: Boolean(office),
    queryFn: () =>
      apiFetch<OpeningGrid>(`${at(office ?? '')}/grid/`, {
        query: { q: q || undefined, pool: pool || undefined, page, page_size: 25 },
      }),
  });

function useRefresh() {
  const client = useQueryClient();
  return () => client.invalidateQueries({ queryKey: KEY });
}

export function useSaveOpeningLines(office: string) {
  const refresh = useRefresh();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (lines: LineInput[]) =>
      apiFetch<{ saved: number; removed: number }>(`${at(office)}/lines/`, {
        method: 'PUT',
        body: { lines },
      }),
    onSuccess: refresh,
  });
}

export function useOpeningAction(office: string, action: 'submit' | 'approve' | 'send-back') {
  const refresh = useRefresh();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: (comment?: string) =>
      apiFetch<OpeningDetail>(`${at(office)}/${action}/`, {
        method: 'POST',
        body: action === 'send-back' ? { comment: comment ?? '' } : undefined,
      }),
    onSuccess: refresh,
  });
}

export function useImportOpening(office: string) {
  const refresh = useRefresh();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: ({ file, checkOnly }: { file: File; checkOnly: boolean }) => {
      const form = new FormData();
      form.append('file', file);
      return apiUpload<ImportReport>(`${at(office)}/import/${checkOnly ? '?check=1' : ''}`, form);
    },
    onSuccess: refresh,
  });
}

export const downloadOpeningTemplate = (office: string, code: string) =>
  downloadFile(`${at(office)}/template/`, `opening-${code}.xlsx`);
