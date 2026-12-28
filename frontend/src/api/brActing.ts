import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { OfficeStatus } from './brOrg';
import { apiFetch } from './client';

/** Acting persons, and a store going live (docs/API.md, step 12.3). */
export interface ActingRow {
  id: string;
  office: string;
  office_name_bn: string;
  office_name_en: string;
  post: string;
  person_bn: string;
  person_en: string;
  absent_bn: string;
  absent_en: string;
  starts_on: string;
  ends_on: string;
  reason: string;
  ended_at: string | null;
  state: 'NOW' | 'PLANNED' | 'OVER';
  may_end: boolean;
}

export interface ActingOptions {
  posts: { office: string; office_name_bn: string; office_name_en: string; post: string }[];
  people: {
    id: string;
    name_bn: string;
    name_en: string;
    designation_bn: string;
    designation_en: string;
    office_name_bn: string;
    office_name_en: string;
  }[];
}

export interface ActingInput {
  office: string;
  post: string;
  person: string;
  starts_on: string;
  ends_on: string;
  reason: string;
}

export interface Readiness {
  status: OfficeStatus;
  live_since: string | null;
  checks: { code: string; name_bn: string; name_en: string; ok: boolean }[];
}

const BASE = '/api/v1/br';
const KEY = ['br-org', 'acting'] as const;

export const useActing = () =>
  useQuery({ queryKey: KEY, queryFn: () => apiFetch<ActingRow[]>(`${BASE}/acting/`) });

export const useActingOptions = () =>
  useQuery({
    queryKey: [...KEY, 'options'],
    queryFn: () => apiFetch<ActingOptions>(`${BASE}/acting/options/`),
  });

export const useReadiness = (key: string | null, enabled: boolean) =>
  useQuery({
    queryKey: ['br-org', 'live', key],
    queryFn: () => apiFetch<Readiness>(`${BASE}/offices/${key}/live/`),
    enabled: enabled && key !== null,
  });

function useChange<TVars, TOut>(fn: (vars: TVars) => Promise<TOut>) {
  const client = useQueryClient();
  return useMutation({
    meta: { silent: true }, // the page shows the reason itself
    mutationFn: fn,
    onSuccess: () => client.invalidateQueries({ queryKey: ['br-org'] }),
  });
}

export const useNameActing = () =>
  useChange((body: ActingInput) =>
    apiFetch<ActingRow>(`${BASE}/acting/`, { method: 'POST', body }),
  );

export const useEndActing = () =>
  useChange((id: string) => apiFetch<ActingRow>(`${BASE}/acting/${id}/end/`, { method: 'POST' }));

export const useGoLive = () =>
  useChange((key: string) =>
    apiFetch<Readiness>(`${BASE}/offices/${key}/live/`, { method: 'POST' }),
  );
