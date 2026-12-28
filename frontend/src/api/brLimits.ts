import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { apiFetch, apiUpload } from './client';
import { downloadFile } from './imports';

/** Typed client for the limits per post and person (docs/API.md, step 13.2). The server decides; this only asks. */
const BASE = '/api/v1/br/store-settings/limits';

export const LIMIT_POSTS = ['MATE', 'KEYMAN', 'WAYMAN', 'OTHER'] as const;
export type LimitPost = (typeof LIMIT_POSTS)[number];

export interface Limit {
  id: string;
  /** Empty: it holds for every store. */
  office: string;
  post: LimitPost | '';
  employee: string | null;
  employee_name_bn: string;
  employee_name_en: string;
  item: string | null;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  pool: string | null;
  pool_code: string;
  per_issue: string | null;
  per_month: string | null;
}

export interface LimitInput {
  office?: string;
  post?: string;
  employee?: string | null;
  item?: string | null;
  pool?: string | null;
  per_issue?: string | null;
  per_month?: string | null;
}

export interface LimitImport {
  rows: number;
  errors: { row: number; column: string }[];
  changes: {
    row: number;
    store: string;
    post: string;
    person_mobile: string;
    item_code: string;
    category: string;
    per_issue: string | null;
    per_month: string | null;
    was: { per_issue: string | null; per_month: string | null } | null;
    action: 'created' | 'changed' | 'same';
  }[];
  created: number;
  changed: number;
  same: number;
  saved: boolean;
}

const KEY = ['br-limits'] as const;
const refresh = (client: QueryClient) => client.invalidateQueries({ queryKey: KEY });

/** The limits of one store; `''`: those that hold for every store. */
export const useLimits = (office: string) =>
  useQuery({
    queryKey: [...KEY, 'of', office],
    queryFn: () => apiFetch<Limit[]>(`${BASE}/`, { query: office ? { office } : {} }),
  });

function useWrite<I, O>(run: (input: I) => Promise<O>) {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: run,
    onSuccess: () => refresh(client),
  });
}

export const useSaveLimit = () =>
  useWrite((input: { id?: string; body: LimitInput }) =>
    input.id
      ? apiFetch<Limit>(`${BASE}/${input.id}/`, { method: 'PATCH', body: input.body })
      : apiFetch<Limit>(`${BASE}/`, { method: 'POST', body: input.body }),
  );

export const useRemoveLimit = () =>
  useWrite((id: string) => apiFetch<void>(`${BASE}/${id}/`, { method: 'DELETE' }));

export const useCopyLimits = () =>
  useWrite((body: { from_office: string; to_offices: string[]; replace: boolean }) =>
    apiFetch<{ created: number; replaced: number; skipped: number }>(`${BASE}/copy/`, {
      method: 'POST',
      body,
    }),
  );

export const downloadLimits = () => downloadFile(`${BASE}/excel/`, 'limits.xlsx');

/** `check`: only say what the file would change. */
export const useImportLimits = () =>
  useWrite(({ file, check }: { file: File; check: boolean }) => {
    const form = new FormData();
    form.append('file', file);
    return apiUpload<LimitImport>(`${BASE}/excel/${check ? '?check=1' : ''}`, form);
  });

/** Where the person stands with one line (`services_limits.Check`). Numbers arrive as text. */
export interface LimitCheck {
  item: string;
  asked: string;
  used: string;
  /** What may still be drawn now without the AEN/SAEN; null: no limit. */
  left: string | null;
  over: boolean;
  why: ('issue' | 'month')[];
  rule: {
    by: 'person' | 'post';
    post: LimitPost | '';
    of: 'item' | 'category';
    every_store: boolean;
    per_issue: string | null;
    per_month: string | null;
  } | null;
}

export interface LimitAsk {
  item: string;
  pool?: string;
  qty: string;
}

const nameOf = (l: { item: string; pool?: string }) => `${l.item}|${l.pool ?? ''}`;

/** The check of a paper while it is typed, a moment after the last key. `person`: an employee, `me`, or `''` for
 *  office use; undefined while nobody is chosen (nothing is asked then). `day`: the real date, its month counts. Returns the answer for a line. */
export function useLimitCheck(
  office: string | undefined,
  person: string | undefined,
  lines: LimitAsk[],
  but?: string,
  day?: string,
): (line: { item: string; pool?: string }) => LimitCheck | undefined {
  const asked = lines
    .filter((l) => l.item)
    .map((l) => ({ item: l.item, pool: l.pool ?? '', qty: l.qty.trim().slice(0, 30) }));
  const text = JSON.stringify(asked);
  const [settled, setSettled] = useState(text);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(text), 300);
    return () => clearTimeout(timer);
  }, [text]);
  const found = useQuery({
    queryKey: [...KEY, 'check', office, person, but ?? '', day ?? '', settled],
    enabled: Boolean(office) && person !== undefined && settled !== '[]',
    placeholderData: keepPreviousData,
    meta: { silent: true }, // only a hint: the server checks again when the paper is sent
    queryFn: async () => {
      const said = JSON.parse(settled) as typeof asked;
      const checks = await apiFetch<LimitCheck[]>('/api/v1/br/limits/check/', {
        method: 'POST',
        body: { office, person, but: but || null, day: day || null, lines: said },
      });
      return Object.fromEntries(said.map((l, i) => [nameOf(l), checks[i]]));
    },
  });
  return (line) => (person === undefined ? undefined : found.data?.[nameOf(line)]);
}
