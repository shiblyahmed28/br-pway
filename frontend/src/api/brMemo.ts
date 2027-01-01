import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import { downloadFile } from './imports';
import { usePagedList, type ListParams } from './paged';

/** Typed client for the memo numbers and their register (docs/API.md, step 14.1). The server decides; this only asks. */
const SETTINGS = '/api/v1/br/store-settings/memo/';
const REGISTER = '/api/v1/br/memo-register/';
const KEY = ['br-memo'] as const;

export const PAPER_KINDS = ['CHALLAN', 'GATE_PASS', 'TRANSFER_ORDER', 'MONTHLY_RETURN'] as const;
export type MemoKind = 'MAIN' | (typeof PAPER_KINDS)[number];

export interface MemoNumber {
  id: string;
  kind: MemoKind;
  digits: number;
  text: string;
  parts: Record<string, string>;
  valid_from: string;
  state: 'COMING' | 'IN_FORCE' | 'PAST';
  reason: string;
  removable: boolean;
}

export interface MemoStore {
  key: string;
  name_bn: string;
  name_en: string;
  numbers: MemoNumber[];
}

export interface MemoOverview {
  formats: Record<string, { name: string; length: number }[]>;
  kinds: MemoKind[];
  today: string;
  stores: MemoStore[];
}

export interface MemoInput {
  office: string;
  kind: MemoKind;
  digits: number;
  parts: Record<string, string>;
  valid_from: string;
  reason: string;
}

export interface MemoEntry {
  id: string;
  number: string;
  year: number;
  kind: Exclude<MemoKind, 'MAIN'>;
  date: string;
  office: string;
  office_name_bn: string;
  office_name_en: string;
  receiver_bn: string;
  receiver_en: string;
  state: 'GIVEN' | 'CANCELLED';
  /** In Bangla, as the register keeps it. */
  cancel_reason: string;
  cancel_reason_en: string;
  /** The address of the paper; empty when it has no print of its own. */
  link: string;
}

export const useMemoNumbers = () =>
  useQuery({ queryKey: KEY, queryFn: () => apiFetch<MemoOverview>(SETTINGS) });

function useWrite<I, O>(run: (input: I) => Promise<O>) {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: run,
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}

/** What the paper would print, or the refusal saving would give. */
export const usePreviewMemo = () =>
  useMutation({
    meta: { silent: true },
    mutationFn: (body: MemoInput) =>
      apiFetch<{ text: string; preview_bn: string }>(SETTINGS, {
        method: 'POST',
        query: { check: 1 },
        body,
      }),
  });

export const useSaveMemo = () =>
  useWrite((body: MemoInput) => apiFetch<{ id: string }>(SETTINGS, { method: 'POST', body }));

export const useRemoveMemo = () =>
  useWrite(({ id, reason }: { id: string; reason: string }) =>
    apiFetch<void>(`${SETTINGS}${id}/`, { method: 'DELETE', body: { reason } }),
  );

export const useMemoRegister = (params: ListParams) =>
  usePagedList<MemoEntry>('br-memo-register', REGISTER, params);

export const downloadRegister = (params: Record<string, string>) => {
  const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
  return downloadFile(`${REGISTER}excel/${query ? `?${query}` : ''}`, 'memo-register.xlsx');
};

export const downloadMemoPaper = (row: MemoEntry) => downloadFile(row.link, `${row.number}.pdf`);
