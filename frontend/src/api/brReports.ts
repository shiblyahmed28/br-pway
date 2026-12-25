import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';
import { downloadFile } from './imports';

/** Typed client for the BR report catalogue (docs/API.md, prompt 6.4). */
export interface CatalogueReport {
  code: string;
  group: string;
  name_bn: string;
  name_en: string;
  desc_bn: string;
  desc_en: string;
  filters: string[];
  formats: string[];
}
export interface ReportColumn {
  key: string;
  bn: string;
  en: string;
  kind: 'text' | 'qty' | 'money' | 'int' | 'date';
}
export interface ReportData {
  code: string;
  title_bn: string;
  title_en: string;
  note_bn: string;
  columns: ReportColumn[];
  rows: Record<string, string | number | boolean | null>[];
  count: number;
  totals: Record<string, string | number>;
}
export type ReportFilters = Partial<
  Record<'office' | 'pool' | 'grade' | 'q' | 'from' | 'to' | 'state' | 'stage', string>
>;

const BASE = '/api/v1/br/reports';
const clean = (f: ReportFilters) =>
  Object.fromEntries(Object.entries(f).filter(([, v]) => v !== undefined && v !== ''));

export const useCatalogue = () =>
  useQuery({
    queryKey: ['br-reports', 'catalogue'],
    queryFn: () =>
      apiFetch<{
        groups: string[];
        reports: CatalogueReport[];
        stores: { key: string; name_bn: string; name_en: string }[];
        pools: { code: string; name_bn: string; name_en: string }[];
        grades: { code: string; name_bn: string; name_en: string }[];
      }>(`${BASE}/catalogue/`),
  });

export const useReportData = (code: string | null, filters: ReportFilters) =>
  useQuery({
    queryKey: ['br-reports', 'run', code, clean(filters)],
    enabled: Boolean(code),
    queryFn: () => apiFetch<ReportData>(`${BASE}/${code}/`, { query: clean(filters) }),
  });

export const downloadReport = (
  code: string,
  fmt: 'pdf' | 'xlsx' | 'docx',
  filters: ReportFilters,
) => {
  const query = new URLSearchParams({ ...clean(filters), fmt } as Record<string, string>);
  return downloadFile(`${BASE}/${code}/?${query.toString()}`, `${code}.${fmt}`);
};

/** Scheduled e-mail reports (docs/API.md, prompt 6.6): a person's own standing orders. */
export type Frequency = 'DAILY' | 'WEEKLY' | 'MONTHLY';
export interface ReportSchedule {
  id: string;
  report_code: string;
  report_bn: string;
  report_en: string;
  fmt: 'pdf' | 'xlsx' | 'docx';
  frequency: Frequency;
  weekday: number;
  day_of_month: number;
  params: Record<string, string>;
  active: boolean;
  last_sent_on: string | null;
  last_status: string;
  owner?: string;
  owner_name?: string;
}
export type ScheduleInput = Partial<
  Pick<ReportSchedule, 'report_code' | 'fmt' | 'frequency' | 'weekday' | 'day_of_month' | 'active'>
> & { params?: Record<string, string>; owner?: string };

const SCHEDULES = '/api/v1/br/report-schedules';
const SKEY = ['br-reports', 'schedules'];

export const useSchedules = (enabled: boolean) =>
  useQuery({
    queryKey: SKEY,
    enabled,
    queryFn: () => apiFetch<{ results: ReportSchedule[] }>(`${SCHEDULES}/`),
  });

export interface SchedulePerson {
  user_id: string;
  name_bn: string;
  name_en: string;
  designation_name_bn: string;
  designation_name_en: string;
}

/** People one may set a schedule for (needs the "for others" right). */
export const useSchedulePeople = (q: string, enabled: boolean) =>
  useQuery({
    queryKey: [...SKEY, 'people', q],
    enabled,
    queryFn: () => apiFetch<SchedulePerson[]>(`${SCHEDULES}/people/`, { query: { q } }),
  });

export function useScheduleActions() {
  const client = useQueryClient();
  const done = () => client.invalidateQueries({ queryKey: SKEY });
  return {
    create: useMutation({
      meta: { silent: true }, // the page shows the reason itself
      mutationFn: (body: ScheduleInput) =>
        apiFetch<ReportSchedule>(`${SCHEDULES}/`, { method: 'POST', body }),
      onSuccess: done,
    }),
    change: useMutation({
      meta: { silent: true }, // the page shows the reason itself
      mutationFn: ({ id, ...body }: ScheduleInput & { id: string }) =>
        apiFetch<ReportSchedule>(`${SCHEDULES}/${id}/`, { method: 'PATCH', body }),
      onSuccess: done,
    }),
    remove: useMutation({
      meta: { silent: true }, // the page shows the reason itself
      mutationFn: (id: string) => apiFetch<void>(`${SCHEDULES}/${id}/`, { method: 'DELETE' }),
      onSuccess: done,
    }),
    sendNow: useMutation({
      meta: { silent: true }, // the page shows the reason itself
      mutationFn: (id: string) =>
        apiFetch<ReportSchedule>(`${SCHEDULES}/${id}/send/`, { method: 'POST', body: {} }),
      onSuccess: done,
    }),
  };
}
