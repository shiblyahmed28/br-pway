import type { PermissionDef } from '@/api/rbac';

export const ACTIONS = ['view', 'create', 'approve'] as const;
export type MatrixAction = (typeof ACTIONS)[number];

export interface MatrixRow {
  /** The code without its last part, e.g. `inventory.stock`. */
  resource: string;
  label_en: string;
  label_bn: string;
  /** code per standard action, when the registry has it. */
  cells: Partial<Record<MatrixAction, PermissionDef>>;
  /** Codes whose last part is not view, create or approve (manage, post, export...). */
  other: PermissionDef[];
}

export interface MatrixGroup {
  module: string;
  rows: MatrixRow[];
}

/** Module x (view, create, approve) from the permission registry. The registry is the only source of codes. */
export function buildMatrix(defs: PermissionDef[]): MatrixGroup[] {
  const groups = new Map<string, Map<string, MatrixRow>>();
  for (const def of defs) {
    const parts = def.code.split('.');
    const last = parts.pop() ?? '';
    const resource = parts.join('.') || def.code;
    const rows = groups.get(def.module) ?? new Map<string, MatrixRow>();
    groups.set(def.module, rows);
    const row = rows.get(resource) ?? {
      resource,
      label_en: def.name_en,
      label_bn: def.name_bn,
      cells: {},
      other: [],
    };
    rows.set(resource, row);
    if ((ACTIONS as readonly string[]).includes(last)) {
      row.cells[last as MatrixAction] = def;
      if (last === 'view') {
        row.label_en = def.name_en;
        row.label_bn = def.name_bn;
      }
    } else {
      row.other.push(def);
    }
  }
  return [...groups.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([module, rows]) => ({
      module,
      rows: [...rows.values()].sort((a, b) => a.resource.localeCompare(b.resource)),
    }));
}

/** Add or remove `code` from the list without duplicates. */
export function toggleCode(codes: string[], code: string, on: boolean): string[] {
  const rest = codes.filter((c) => c !== code);
  return on ? [...rest, code].sort() : rest;
}
