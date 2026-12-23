import { useQuery } from '@tanstack/react-query';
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
  Record<'office' | 'pool' | 'grade' | 'q' | 'from' | 'to', string>
>;

const BASE = '/api/v1/br/reports';
const clean = (f: ReportFilters) =>
  Object.fromEntries(Object.entries(f).filter(([, v]) => v !== undefined && v !== ''));

export const useCatalogue = () =>
  useQuery({
    queryKey: ['br-reports', 'catalogue'],
    queryFn: () => apiFetch<{ groups: string[]; reports: CatalogueReport[] }>(`${BASE}/catalogue/`),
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
