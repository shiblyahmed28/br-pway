import { useQuery } from '@tanstack/react-query';
import { apiFetch } from './client';

/** GET /br/dashboard/{type}/?offices= (docs/API.md, 7.1). Decimals arrive as strings: the page converts them. */
export interface DashKpi {
  key: string;
  value: number | string;
  of?: number;
  link: string;
}
export interface DashOffice {
  key: string;
  name_bn: string;
  name_en: string;
}
export interface DashReorder {
  office: string;
  office_name_bn: string;
  item_code: string;
  item_name_bn: string;
  item_name_en: string;
  office_name_en: string;
  pool: string;
  grade: string;
  unrestricted: number | string;
  reorder_level: number | string | null;
  out_of_stock: boolean;
}
export interface DashStore extends DashOffice {
  office: string;
  value: number | string;
  lines: number;
  below: number;
  out: number;
  spark?: number[];
  /** False: the store has not gone live, so its empty figures say nothing. */
  live?: boolean;
}
export interface DashReturnStatus {
  month: string;
  submitted: number;
  of: number;
  late: number;
  link: string;
}
export interface Dashboard {
  type: string;
  day: string;
  offices: DashOffice[];
  kpis?: DashKpi[];
  alerts?: {
    id: string;
    office: string;
    name_bn: string;
    name_en: string;
    month: string;
    status: string;
    due_on: string;
    late: boolean;
    link: string;
  }[];
  trend?: {
    month: string;
    receipts: number | string;
    issues: number | string;
    value: number | string;
  }[];
  by_pool?: {
    pool: string;
    name_bn?: string;
    name_en?: string;
    value: number | string;
    link: string;
  }[];
  by_zone?: { code: string; name_bn: string; name_en: string; value: number | string }[];
  by_den?: { code: string; name_bn: string; name_en: string; value: number | string }[];
  top_used?: {
    item_code: string;
    name_bn: string;
    name_en: string;
    qty: number | string;
    link: string;
  }[];
  dead_stock?: {
    count: number;
    value: number | string;
    link: string;
    items: {
      office: string;
      office_name_bn: string;
      office_name_en: string;
      item_code: string;
      name_bn: string;
      name_en: string;
      pool: string;
      grade: string;
      months: number;
      value: number | string;
    }[];
  };
  stores?: DashStore[];
  returns?: DashReturnStatus;
  returns_by_den?: (DashReturnStatus & { den: string; name_bn: string; name_en: string })[];
  pending?: {
    count: number;
    link: string;
    items: {
      title_bn: string;
      title_en: string;
      detail_bn: string;
      detail_en: string;
      link: string;
    }[];
  };
  reorder?: DashReorder[];
  reorder_link?: string;
  admin?: {
    offices: number;
    users: number;
    roles: number;
    items: number;
    deliveries_failed: number;
    failed_logins: number | null;
    failed_logins_unknown?: number | null;
    audit_tail: { at: string; action: string; object_type: string }[];
  };
}

export const useDashboard = (type: string | undefined, offices: string[]) =>
  useQuery({
    queryKey: ['br-dashboard', type, offices],
    enabled: Boolean(type),
    queryFn: () =>
      apiFetch<Dashboard>(`/api/v1/br/dashboard/${type}/`, {
        query: { offices: offices.length ? offices.join(',') : undefined },
      }),
  });
