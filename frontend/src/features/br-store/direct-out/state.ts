import type { DirectOutFull, DirectOutInput, StockItem, WorkTypeRef } from '@/api/brDirectOut';
import { parseKm } from '@/features/br-org/kmNotation';

export type ReceiverKind = 'GANG_MEMBER' | 'EMPLOYEE' | 'OFFICE_USE';
export type Via = 'PHONE' | 'IN_PERSON' | 'APP';
export const SIDES = ['Up', 'Down', 'Yard'] as const;

export interface LineState {
  key: string;
  item: string;
  pool: string;
  grade: string;
  qty: string;
}

export interface FormState {
  office: string;
  kind: ReceiverKind;
  gang: string;
  person: string;
  via: Via;
  lines: LineState[];
  workType: string;
  sides: string[];
  kmFrom: string;
  kmTo: string;
  description: string;
  recovery: boolean;
  recoveryQty: string;
  /** The paper being corrected after a send back, and why it came back; empty for a new issue. */
  paper: string;
  paperNote: string;
}

let counter = 0;
export const newLine = (): LineState => ({
  key: `l${Date.now()}-${counter++}`,
  item: '',
  pool: '',
  grade: '',
  qty: '',
});

export const emptyForm = (office: string): FormState => ({
  office,
  kind: 'GANG_MEMBER',
  gang: '',
  person: '',
  via: 'PHONE',
  lines: [newLine()],
  workType: '',
  sides: [],
  kmFrom: '',
  kmTo: '',
  description: '',
  recovery: false,
  recoveryQty: '',
  paper: '',
  paperNote: '',
});

const plain = (v: string | null): string => (v === null || v === '' ? '' : String(Number(v)));

/** The form filled from a paper that was sent back. `stock` holds the item rows found now; what the paper itself
 *  holds back counts as free, because the hold is made again when it is changed. */
export function fromPaper(doc: DirectOutFull, stock: StockItem[], workTypes: WorkTypeRef[]): Saved {
  const items: Record<string, StockItem> = {};
  for (const line of doc.lines) {
    const row = items[line.item] ??
      stock.find((s) => s.id === line.item) ?? {
        id: line.item,
        code: line.item_code,
        name_bn: line.item_name_bn,
        name_en: line.item_name_en,
        uom: line.uom,
        ft_in: false,
        stock: [],
        limits: [],
      };
    const same = (s: { pool: string; grade: string }) =>
      s.pool === line.pool && s.grade === line.grade;
    const free = num(row.stock.find(same)?.available) + num(line.qty);
    items[line.item] = {
      ...row,
      stock: [
        ...row.stock.filter((s) => !same(s)),
        { pool: line.pool, grade: line.grade, available: String(free) },
      ],
    };
  }
  return {
    items,
    form: {
      office: doc.office,
      kind: doc.receiver_kind,
      gang: doc.gang ?? '',
      person: doc.employee ?? '',
      via: doc.request_via,
      lines: doc.lines.map((l) => ({
        ...newLine(),
        item: l.item,
        pool: l.pool,
        grade: l.grade,
        qty: plain(l.qty),
      })),
      workType: workTypes.find((w) => w.code === doc.work_type)?.id ?? '',
      sides: doc.line_side,
      kmFrom: plain(doc.km_from),
      kmTo: plain(doc.km_to),
      description: doc.work_desc_bn,
      recovery: doc.expects_recovery,
      recoveryQty: plain(doc.expected_recovery_qty),
      paper: doc.id,
      paperNote: doc.note,
    },
  };
}

const draftKey = (office: string) => `br-direct-out-draft:${office}`;

export interface Saved {
  form: FormState;
  items: Record<string, StockItem>;
}

/** The draft the keeper left in this browser (autosave: the form and the item rows it shows). Nothing is held in
 *  stock until it is sent, and the server checks everything again then. */
export function loadDraft(office: string): Saved | null {
  try {
    const raw = localStorage.getItem(draftKey(office));
    if (!raw) return null;
    const saved = JSON.parse(raw) as Partial<Saved>;
    return { form: { ...emptyForm(office), ...saved.form }, items: saved.items ?? {} };
  } catch {
    return null;
  }
}
export const saveDraft = (saved: Saved): void => {
  try {
    localStorage.setItem(draftKey(saved.form.office), JSON.stringify(saved));
  } catch {
    /* storage full or blocked: the form still works */
  }
};
export const clearDraft = (office: string): void => {
  try {
    localStorage.removeItem(draftKey(office));
  } catch {
    /* nothing to clear */
  }
};

export const num = (v: string | number | null | undefined): number => {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
};

/** Does a value limit apply to stock that has no cost? Then the line needs approval whatever its quantity. */
export const costUnknown = (line: LineState, item: StockItem | undefined): boolean =>
  Boolean(
    item?.limits.find((l) => l.pool === line.pool)?.cost_unknown_grades?.includes(line.grade),
  );

/** Is a line over its item's limit? Mirrors the server (`policy.evaluate`) for the warning only; the server decides. */
export function lineStatus(line: LineState, item: StockItem | undefined): 'within' | 'over' {
  if (!item) return 'within';
  const limit = item.limits.find((l) => l.pool === line.pool);
  const qty = num(line.qty);
  if (!limit || qty <= 0) return 'within';
  const issue = limit.per_issue_qty !== null && qty > num(limit.per_issue_qty);
  const month =
    limit.per_month_qty !== null && num(limit.used_qty) + qty > num(limit.per_month_qty);
  return issue || month || costUnknown(line, item) ? 'over' : 'within';
}

export function toInput(form: FormState): DirectOutInput {
  return {
    office: form.office,
    receiver:
      form.kind === 'OFFICE_USE' ? { kind: form.kind } : { kind: form.kind, employee: form.person },
    request_via: form.via,
    work: {
      work_type: form.workType,
      line_side: form.sides,
      km_from: String(parseKm(form.kmFrom)),
      km_to: String(parseKm(form.kmTo)),
      description: form.description,
      expects_recovery: form.recovery,
      expected_recovery_qty: form.recovery ? form.recoveryQty : '',
    },
    lines: form.lines
      .filter((l) => l.item)
      .map((l) => ({ item: l.item, pool: l.pool, grade: l.grade, qty: l.qty })),
  };
}

export const receiverReady = (f: FormState): boolean =>
  f.kind === 'OFFICE_USE' || Boolean(f.person);
export const itemsReady = (f: FormState): boolean =>
  f.lines.some((l) => l.item) &&
  f.lines.filter((l) => l.item).every((l) => l.pool && l.grade && l.qty.trim() !== '');
export const workReady = (f: FormState): boolean =>
  Boolean(f.workType) && (f.kind === 'OFFICE_USE' || f.description.trim() !== '');
