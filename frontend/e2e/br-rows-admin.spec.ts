import { expect as check, test } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  as,
  call,
  choose,
  codeFor,
  enterCode,
  facts,
  freshCodeLimit,
  inBackend,
  leave,
  loginInEnglish,
  shot,
  upload,
} from './br-helpers';

// The rows of docs/MANUALS.md on the item master, the clean-up, store settings, opening stock, the map and messages.
// On the stack of `make e2e`, after br-demo.spec.ts (its step 1 makes the office TST that opens its stock here).
// Settings and rights that a test changes are put back; items made here start with "E2E " and go with the stack.
test.use({ actionTimeout: 15_000 });
const expect = check.configure({ timeout: 20_000 });
test.setTimeout(240_000);
test.beforeEach(freshCodeLimit);
test.afterAll(leave);

type Limit = {
  id: string;
  post: string;
  employee_name_bn: string;
  item_code: string;
  per_issue: string | null;
  per_month: string | null;
};
const RB = 'SSAE/WAY-RB';
const KST = 'SSAE/WAY-KST';
const TST = '/opening/SSAE/WAY-TST/';
const CLIP = 'ইলাস্টিক রেল ক্লিপ ৯০ পাঃ এ';
const XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
const BOSS = `
import json
from apps.br_org import services
from apps.br_org.models import BrRoleProfile, Employee, Office
from apps.masterdata.models import Item
from core.accounts.models import User
from core.settings_registry import services as settings
org = services.br_organization()
boss = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
`;
const set = (code: string, value: string) =>
  inBackend(`${BOSS}settings.set_value(boss, "${code}", ${value}, organization=org)`);
const ok = <T>(r: { status: number; text: string; body: T }): T => {
  expect(r.status, r.text).toBeLessThan(300);
  return r.body;
};
/** An Excel file with these rows, as the browser would upload it. */
const sheet = (rows: unknown[][]) => ({
  name: 'rows.xlsx',
  mimeType: XLSX,
  buffer: Buffer.from(
    facts<string>(`
import base64, io, json
from openpyxl import Workbook
book = Workbook()
for row in json.loads(r'''${JSON.stringify(rows)}'''):
    book.active.append(row)
out = io.BytesIO(); book.save(out)
print("E2E " + json.dumps(base64.b64encode(out.getvalue()).decode()))`),
    'base64',
  ),
});
const lastAudit = (action: string) =>
  facts<{ before?: unknown; after?: unknown } | null>(`${BOSS}
from core.audit.models import AuditLog
row = AuditLog.objects.filter(action="${action}").order_by("-at").first()
print("E2E " + json.dumps(row.changes if row else None, default=str))`);

test('TC-ITEMS-1 to 6: the item master is read, filtered, warned, changed and imported', async ({
  browser,
}) => {
  const admin = await as(browser, 'br.admin', '/br/items');
  for (const name of ['Items', 'With allowed categories', 'With sanction scale', 'With papers'])
    await expect(admin.getByText(name, { exact: true }).first()).toBeVisible();
  await shot(admin, 'rows-items');
  type Row = { id: string; code: string; pools: string[]; gauge: string; name_bn: string };
  const list = async (q: string) =>
    ok(
      await call<{ results: Row[]; count: number; kpis: { items: number } }>(
        admin,
        'get',
        `/items/?${q}`,
      ),
    );
  const all = await list('');
  const petty = await list('pool=PET');
  expect(petty.count).toBeLessThan(all.count);
  expect(petty.results.every((r) => r.pools.includes('PET'))).toBe(true);
  expect(petty.kpis.items).toBe(all.kpis.items);
  await choose(admin, 'Stock category', 'Petty Stock');
  await admin.getByLabel('Name, code').first().fill(CLIP);
  await admin.keyboard.press('Enter');
  await expect(admin.getByRole('row', { name: new RegExp(CLIP) }).first()).toBeVisible();

  await admin.getByRole('button', { name: 'New item' }).click();
  const drawer = admin.getByRole('dialog');
  await drawer.getByLabel('Name (Bangla)').fill(CLIP);
  await expect(drawer.getByText('Similar name found.', { exact: false })).toBeVisible();
  await expect(drawer.getByText(/PW-/).first()).toBeVisible();
  await shot(admin, 'rows-item-similar');
  await admin.keyboard.press('Escape');
  const run = Date.now().toString().slice(-6);
  const units = facts<{ uom: string; cat: string }>(`${BOSS}
i = Item.objects.get(name_bn="${CLIP}")
print("E2E " + json.dumps({"uom": str(i.base_uom_id), "cat": str(i.category_id)}))`);
  const twin = { name_bn: CLIP, name_en: `E2E twin ${run}`, base_uom: units.uom, group: 'FAST' };
  const refused = await call(admin, 'post', '/items/', twin);
  expect(refused.status).toBe(400);

  const good = [
    [
      'name_bn',
      'name_en',
      'unit',
      'group',
      'pools',
      'gauge',
      'rail_section',
      'reorder_level',
      'sanction_scale',
    ],
    [`পরীক্ষা বোল্ট ${run}`, `E2E bolt ${run}`, 'NOS', 'MISC', 'IMP;PET', 'BG', '', 10, 250],
  ];
  const bad = [...good, [`ভুল ${run}`, '', 'NOS', 'MISC', 'ZZZ', '', '', '', '']];
  const failed = await upload(admin, '/br/items/import/', sheet(bad));
  expect(JSON.stringify(failed.body.errors)).toContain('3'); // the row is named, and nothing is saved
  expect((await list(`q=${encodeURIComponent(`E2E bolt ${run}`)}`)).count).toBe(0);
  expect((await upload(admin, '/br/items/import/', sheet(good))).status).toBe(200);
  const mine = (await list(`q=${encodeURIComponent(`E2E bolt ${run}`)}`)).results[0]!;
  expect(mine.pools.sort()).toEqual(['IMP', 'PET']);

  await admin.goto('/br/items');
  await admin.getByLabel('Name, code').first().fill(mine.code);
  await admin.keyboard.press('Enter');
  await admin
    .getByRole('row', { name: new RegExp(mine.code) })
    .getByRole('button', { name: 'Edit' })
    .click();
  await choose(drawer, 'Gauge', /MG|Metre/);
  await drawer.getByLabel('Sanction scale', { exact: true }).fill('300');
  await choose(drawer, 'Add a store', /Kushtia/, 'Kushtia');
  await drawer.getByLabel(/^Sanction scale SSAE/).fill('40');
  await drawer.getByLabel('Default IMP').fill('25');
  await drawer.getByRole('button', { name: 'Save' }).click();
  await expect(admin.getByText('Item saved.')).toBeVisible();
  await admin.reload();
  await admin.getByLabel('Name, code').first().fill(mine.code);
  await admin.keyboard.press('Enter');
  await admin
    .getByRole('row', { name: new RegExp(mine.code) })
    .getByRole('button', { name: 'Edit' })
    .click();
  await expect(drawer.getByLabel('Sanction scale', { exact: true })).toHaveValue(/^300/);
  await expect(drawer.getByLabel(/^Sanction scale SSAE/)).toHaveValue(/^40/);
  await expect(drawer.getByLabel('Default IMP')).toHaveValue(/^25/);
  await shot(admin, 'rows-item-edit');

  const keeper = await as(browser, 'sk.rb', '/br/items');
  // a keeper reads the list (br.items.view) but changes nothing, and the server refuses writes
  await expect(keeper.locator('.ant-table-row').first()).toBeVisible();
  for (const name of ['New item', 'Excel import', 'Save'])
    await expect(keeper.getByRole('button', { name })).toHaveCount(0);
  expect((await call(keeper, 'get', '/items/')).status).toBe(200);
  expect((await call(keeper, 'post', '/items/', twin)).status).toBe(403);
});

test('ITEM-2 to 5: groups are read, a group without a category blocks, the rest is approved', async ({
  browser,
}) => {
  const run = Date.now().toString().slice(-6);
  const admin = await as(browser, 'br.admin', '/br/items/cleanup');
  const before = facts<number>(`${BOSS}print("E2E", Item.objects.count())`);
  const text = [
    'slno\tItem\tcategories\tsubcategories',
    `1\tপরীক্ষা ক্লিপ ${run}\tইমপ্রেস স্টক\t(New)`,
    `2\tপরীক্ষা  ক্লিপ -${run}\tপেটি স্টক\t(New)`,
    `3\tপরীক্ষা তেল ${run}\tঅজানা\t(New)`,
    `4\tপরীক্ষা বাদ ${run}\tইমপ্রেস স্টক\t[NULL]`,
  ].join('\n');
  await admin.locator('input[type=file]').setInputFiles({
    name: `rows-${run}.tsv`,
    mimeType: 'text/tab-separated-values',
    buffer: Buffer.from(text),
  });
  await expect(admin.getByText('Batch made from the file.')).toBeVisible();
  await expect(admin.getByText('Not one of the five categories').first()).toBeVisible();
  await expect(admin.getByText('Condition missing: taken as New').first()).toBeVisible();
  await shot(admin, 'rows-cleanup');
  type Group = { id: string; key: string; pool_codes: string[] };
  const batches = ok(await call<{ results?: { id: string }[] }>(admin, 'get', '/item-cleanup/'));
  const id = (batches.results ?? (batches as unknown as { id: string }[]))[0]!.id;
  const groups = async () => {
    const b = ok(
      await call<{ groups: Group[] | { results: Group[] } }>(admin, 'get', `/item-cleanup/${id}/`),
    );
    return Array.isArray(b.groups) ? b.groups : b.groups.results;
  };
  const refused = await call(admin, 'post', `/item-cleanup/${id}/approve/`);
  expect([refused.status, refused.code]).toEqual([400, 'no_pool']);
  expect(facts<number>(`${BOSS}print("E2E", Item.objects.count())`)).toBe(before);
  const now = await groups();
  const by = (word: string) => now.find((g) => g.key.includes(word))!;
  const change = (g: Group, body: object) =>
    call(admin, 'patch', `/item-cleanup/${id}/groups/${g.id}/`, body);
  ok(await change(by('ক্লিপ'), { name_en: `E2E clip ${run}` }));
  ok(await change(by('তেল'), { pool_codes: ['CON'], name_en: `E2E oil ${run}` }));
  ok(await change(by('বাদ'), { decision: 'SKIP' }));
  const done = ok(
    await call<{ status: string; report: Record<string, number> }>(
      admin,
      'post',
      `/item-cleanup/${id}/approve/`,
    ),
  );
  expect(done.status).toBe('APPROVED');
  expect(done.report.items_created).toBe(now.length - 1);
  expect((await change(by('তেল'), { pool_codes: ['IMP'] })).status).toBe(409);
  await admin.reload();
  await expect(admin.getByRole('button', { name: 'Approve batch' })).toHaveCount(0);
  const file = await call(admin, 'get', `/item-cleanup/${id}/export/`);
  expect([file.status, file.text.slice(0, 2)]).toEqual([200, 'PK']);
});

test('TC-STORE-1 to 8: the store settings', async ({ browser }) => {
  const S = '/store-settings/';
  const WHY = { reason: 'e2e' };
  const admin = await as(browser, 'br.admin', '/br/settings/store');
  const nav = admin.getByRole('navigation', { name: 'Settings sections' });
  for (const name of [
    'Enforcement (optional steps)',
    'Limits',
    'Approval chains',
    'Work types',
    'Monthly return',
    'OTP and security',
    'Memo numbers',
  ])
    await expect(nav.getByText(name, { exact: true })).toBeVisible();
  type Settings = {
    enforcement: {
      defaults: { incharge: Record<string, { on: boolean }> };
      overrides: { office: string }[];
    };
    chains: { doc_type: string; chain: string[] }[];
    approver_subdiv: string;
  };
  const read = async () => ok(await call<Settings>(admin, 'get', S));
  const start = await read();
  try {
    ok(await call(admin, 'put', `${S}defaults/`, { ...WHY, incharge: { direct_in: false } }));
    await admin.reload();
    await expect(nav).toBeVisible();
    expect((await read()).enforcement.defaults.incharge.direct_in!.on).toBe(false);
    const change = lastAudit('settings.value.changed');
    expect(change?.after).toBe(false);
    expect(change).toHaveProperty('before');

    const own = {
      office: KST,
      txn_type: 'opening',
      incharge_required: false,
      reason: 'one person',
    };
    ok(await call(admin, 'put', `${S}overrides/`, own));
    await admin.reload();
    await expect(admin.getByRole('row', { name: /one person/ })).toBeVisible();
    await shot(admin, 'rows-store-settings');
    const chains = facts<string[][]>(`${BOSS}
from apps.br_store import rulebook
print("E2E " + json.dumps([[s.resolver for s in rulebook.steps("opening", Office.objects.get(key=k))] for k in ("${KST}", "${RB}")]))`);
    expect(chains[0]![0]).toBe('sub_division');
    expect(chains[1]![0]).toBe('office_in_charge');

    const limits = async (o: string) =>
      ok(await call<Limit[]>(admin, 'get', `${S}limits/?office=${o}`));
    const clips = (await limits(RB)).filter((l) => Number(l.per_issue) === 500);
    expect(clips.map((l) => l.post).sort()).toEqual(['KEYMAN', 'MATE', 'OTHER', 'WAYMAN']);
    expect(clips.every((l) => Number(l.per_month) === 4000)).toBe(true);
    const copy = async () =>
      ok(
        await call<{ created: number; skipped: number }>(admin, 'post', `${S}limits/copy/`, {
          from_office: RB,
          to_offices: [KST],
        }),
      );
    const count = (await limits(RB)).length;
    expect((await copy()).created).toBe(count);
    expect(await copy()).toMatchObject({ created: 0, skipped: count });
    for (const l of await limits(KST))
      expect((await call(admin, 'delete', `${S}limits/${l.id}/`)).status).toBe(204);

    ok(
      await call(admin, 'put', `${S}chains/`, {
        ...WHY,
        doc_type: 'damage',
        chain: ['office_in_charge', 'division'],
      }),
    );
    ok(await call(admin, 'put', `${S}approver/`, { ...WHY, mode: 'saen' }));
    const after = await read();
    expect(after.chains.find((c) => c.doc_type === 'damage')!.chain).toEqual([
      'office_in_charge',
      'division',
    ]);
    expect(after.approver_subdiv).toBe('saen');

    const code = `E2E${Date.now().toString().slice(-6)}`;
    const made = ok(
      await call<{ id: string }>(admin, 'post', `${S}work-types/`, {
        code,
        name_bn: 'পরীক্ষা',
        name_en: 'E2E',
      }),
    );
    ok(await call(admin, 'patch', `${S}work-types/${made.id}/`, { is_active: false }));
    const types = ok(
      await call<{ code: string; is_active: boolean }[]>(admin, 'get', `${S}work-types/`),
    );
    expect(types.find((w) => w.code === code)?.is_active).toBe(false);
  } finally {
    await call(admin, 'put', `${S}overrides/`, { ...WHY, office: KST, txn_type: 'opening' });
    await call(admin, 'put', `${S}defaults/`, {
      ...WHY,
      incharge: { direct_in: start.enforcement.defaults.incharge.direct_in!.on },
    });
    await call(admin, 'put', `${S}chains/`, {
      ...WHY,
      ...start.chains.find((c) => c.doc_type === 'damage'),
    });
    await call(admin, 'put', `${S}approver/`, { ...WHY, mode: start.approver_subdiv });
  }
  // TC-STORE-8: the right for Kushtia only changes nothing, only the Admin does
  const grant = (on: boolean) =>
    inBackend(`${BOSS}
from core.rbac import services as rbac
role = BrRoleProfile.objects.get(role__code="SSAE-KST").role
codes = {p.code for p in role.permissions.all()} ${on ? '|' : '-'} {"br.settings.manage"}
rbac.update_role(boss, role, {"permissions": sorted(codes)})`);
  grant(true);
  try {
    const narrow = await as(browser, 'ssae.kst', '/br/dashboard');
    expect((await call(narrow, 'get', `${S}limits/?office=${KST}`)).status).toBe(403);
    expect((await call(narrow, 'get', `${S}limits/?office=${RB}`)).status).toBe(403);
    expect(
      (await call(narrow, 'put', `${S}defaults/`, { ...WHY, incharge: { direct_in: true } }))
        .status,
    ).toBe(403);
  } finally {
    grant(false);
  }
});

test('TC-SET-1 to 4: a master setting changes with a reason, and keeps its history', async ({
  browser,
}) => {
  type Row = { old: unknown; new: unknown; reason: string; office: string | null; by: string };
  type Groups = {
    rows: { code: string; settings: { value: unknown; stores: { office: string }[] }[] }[];
  }[];
  const KEY = '/settings/br.approver.subdiv/';
  const admin = await as(browser, 'br.admin', '/br/settings/store');
  const card = admin.locator('#s-wf');
  await card.getByText('SAEN', { exact: true }).click();
  const box = admin.getByRole('dialog');
  await expect(box.getByRole('button', { name: 'Save' })).toBeDisabled();
  await box.getByLabel('Reason for the change').fill('the AEN is on leave');
  await shot(admin, 'rows-setting-reason');
  await box.getByRole('button', { name: 'Save' }).click();
  await expect(box).toBeHidden();
  try {
    const [last] = ok(await call<Row[]>(admin, 'get', KEY));
    expect(last).toMatchObject({ new: 'saen', reason: 'the AEN is on leave', office: null });
    expect(last!.by).toBeTruthy();
    expect((await call(admin, 'put', KEY, { value: 'aen' })).status).toBe(400); // no reason
    ok(await call(admin, 'put', KEY, { value: 'aen', office: KST, reason: 'e2e' }));
    const groups = ok(await call<Groups>(admin, 'get', '/settings/'));
    const row = groups.flatMap((g) => g.rows).find((r) => r.code === 'subdivision_approver')!;
    expect(row.settings[0]).toMatchObject({ value: 'saen', stores: [{ office: KST }] });
    const ssae = await as(browser, 'ssae.kst', '/br/dashboard');
    expect((await call(ssae, 'put', KEY, { value: 'aen', reason: 'x' })).status).toBe(403);
  } finally {
    await call(admin, 'put', KEY, { value: null, office: KST, reason: 'e2e' });
    await call(admin, 'put', KEY, { value: null, reason: 'e2e' });
  }
});

/** The keeper and the In-Charge of Kushtia hold the same posts at the new office TST for one test. */
const posts = (on: boolean) =>
  inBackend(`${BOSS}
from apps.br_org import services_hrm
from apps.br_org.models import Employee, Office
reach = Office.objects.filter(organization=org)
for name, code in (("sk.kst", "SK"), ("ssae.kst", "SSAE")):
    employee = Employee.objects.get(user__username=name)
    keys = [f"{code}-KST"] + ([f"{code}-TST"] if ${on ? 'True' : 'False'} else [])
    services_hrm.change_roles(employee, list(BrRoleProfile.objects.filter(role__code__in=keys)), reach=reach, actor=boss)`);

test('ORG-23 and ORG-24: a person acts for the In-Charge of another store and it is ended', async ({
  browser,
}) => {
  const admin = await as(browser, 'br.admin', '/br/acting');
  const stand = await as(browser, 'ssae.kst', '/br/dashboard');
  const reads = async () => (await call(stand, 'get', `/opening/${RB}/`)).status;
  expect(await reads()).toBe(404);
  await admin.getByRole('button', { name: 'Name an acting person' }).click();
  const form = admin.getByRole('dialog');
  await choose(form, 'Post', 'SSAE, SSAE/WAY-Rajbari', 'Rajbari');
  const name = facts<string>(`${BOSS}
print("E2E " + json.dumps(Employee.objects.get(user__username="ssae.kst").name_en))`);
  await choose(form, 'Acting person', new RegExp(`^${name} `), name);
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(new Date());
  await form.getByLabel('First day').fill(today);
  await form.getByLabel('Last day').fill(today);
  await form.getByLabel('Reason').fill('E2E leave');
  await shot(admin, 'rows-acting-form');
  await form.getByRole('button', { name: 'Save' }).click();
  await expect(admin.getByText('Acting person named')).toBeVisible();
  const row = admin.getByRole('row', { name: /E2E leave/ });
  await expect(row).toContainText('Acting now');
  await expect(row).toContainText('SSAE/WAY-Rajbari');
  await shot(admin, 'rows-acting');
  expect(await reads()).toBe(200);
  await row.getByRole('button', { name: 'End now' }).click();
  await admin.getByRole('tooltip').getByRole('button', { name: 'End now' }).click();
  await expect(row).toContainText('Over');
  expect(await reads()).toBe(404);
  // somebody without the right may read who acts in the own office, but has no page, and names and ends nobody
  await stand.goto('/br/acting');
  await expect(stand.getByRole('button', { name: 'Name an acting person' })).toHaveCount(0);
  expect((await call(stand, 'get', '/acting/options/')).status).toBe(403);
  expect((await call(stand, 'post', '/acting/', {})).status).toBe(403);
  expect((await call(stand, 'get', '/acting/')).text).not.toContain('E2E leave'); // Rajbari is not their office
});

test('TC-OPEN-1 to 9: the opening stock of a new store, from the first figure to the lock', async ({
  browser,
}) => {
  posts(true);
  try {
    inBackend(`${BOSS}
from apps.br_items.models import OpeningLine, OpeningSession
if OpeningSession.objects.filter(office__key="SSAE/WAY-TST", status="DRAFT").exists():
    OpeningLine.objects.filter(session__office__key="SSAE/WAY-TST").delete()  # test lines of an earlier run`);
    const keeper = await as(browser, 'sk.kst', '/br/opening');
    const incharge = await as(browser, 'ssae.kst', '/br/dashboard');
    const officer = await as(browser, 'aen.rb', '/br/dashboard');
    type Opening = {
      status: string;
      lines: { item: string; qty: string }[];
      return_reason?: string;
      approval?: { steps: unknown[] };
    };
    type Grid = {
      progress: { filled: number };
      results: { id: string; code: string; ft_in: boolean; pools: string[] }[];
    };
    const grid = async (q = '') => ok(await call<Grid>(keeper, 'get', `${TST}grid/${q}`));
    await keeper.waitForLoadState('networkidle');
    await choose(keeper, 'Store', /Test/, 'Test');
    const plain = (await grid('?page_size=500')).results.find((r) => !r.ft_in)!;
    // the first figure is typed and saved by hand in the browser walkthrough (TC-OPEN-1 passed there); here it is
    // written through the same endpoint, and the page is checked to show it
    ok(
      await call(keeper, 'put', `${TST}lines/`, {
        lines: [
          { item: plain.id, pool: plain.pools[0], grade: 'NEW', qty: '120', unit_rate: '10' },
        ],
      }),
    );
    await keeper.reload();
    await choose(keeper, 'Store', /Test/, 'Test');
    await expect(keeper.getByText(/\d+ of \d+ filled/).first()).toBeVisible();
    await shot(keeper, 'rows-opening');
    expect((await grid()).progress.filled).toBeGreaterThanOrEqual(1);
    const line = ok(await call<Opening>(keeper, 'get', TST)).lines[0]!;
    expect(Number(line.qty)).toBe(120);

    const ids = facts<{ rail: string; only: string }>(`${BOSS}
from apps.inventory.models import ItemPool
rail = Item.objects.filter(base_uom__code="FT").first()
print("E2E " + json.dumps({"rail": str(rail.pk), "only": str(Item.objects.get(name_bn="${CLIP}").pk)}))`);
    const railPool =
      (await grid('?page_size=500')).results.find((r) => r.id === ids.rail)?.pools[0] ?? 'PET';
    const put = (rows: object[]) => call<Opening>(keeper, 'put', `${TST}lines/`, { lines: rows });
    ok(
      await put([
        { item: ids.rail, pool: railPool, grade: 'NEW', qty: '712\'-6"', unit_rate: '10' },
      ]),
    );
    const feet = ok(await call<Opening>(keeper, 'get', TST)).lines.find(
      (l) => l.item === ids.rail,
    )!;
    expect(Number(feet.qty)).toBe(712.5);
    const refused = facts<string>(`${BOSS}
from apps.inventory.models import ItemPool
allowed = set(ItemPool.objects.filter(item_id="${ids.only}").values_list("pool__code", flat=True))
every = sorted(set(ItemPool.objects.values_list("pool__code", flat=True)))
print("E2E " + json.dumps(next((c for c in every if c not in allowed), "RLF")))`);
    const kept = ok(await call<Opening>(keeper, 'get', TST)).lines.length;
    for (const [pool, qty] of [
      [refused, '1'],
      ['PET', '-1'],
      ['PET', 'x'],
    ])
      expect(
        (await put([{ item: ids.only, pool, grade: 'NEW', qty }])).status,
        `${pool} ${qty}`,
      ).toBe(400);
    expect(ok(await call<Opening>(keeper, 'get', TST)).lines).toHaveLength(kept);

    const code = facts<string>(
      `${BOSS}print("E2E " + json.dumps(Item.objects.get(name_bn="${CLIP}").code))`,
    );
    const head = ['item code', 'item name', 'pool', 'grade', 'qty', 'unit', 'unit rate'];
    expect((await call(keeper, 'get', `${TST}template/`)).text.slice(0, 2)).toBe('PK');
    const wrong = await upload(
      keeper,
      `/br${TST}import/`,
      sheet([
        head,
        [code, 'x', 'PET', 'NEW', 150, 'NOS', 120],
        [code, 'x', 'ZZZ', 'NEW', 1, 'NOS', null],
      ]),
    );
    expect([(wrong.body.errors as unknown[]).length, wrong.body.saved]).toEqual([1, false]);
    const right = await upload(
      keeper,
      `/br${TST}import/`,
      sheet([head, [code, 'x', 'PET', 'NEW', 150, 'NOS', 120]]),
    );
    expect(right.body).toMatchObject({ errors: [], saved: true });

    ok(await call(keeper, 'post', `${TST}submit/`));
    ok(await call(incharge, 'post', `${TST}send-back/`, { comment: 'Count the clips again' }));
    const back = await call<Opening>(keeper, 'get', TST);
    expect(back.body.status).toBe('DRAFT');
    expect(back.text).toContain('Count the clips again');
    set('br.enforce.incharge_opening', 'False'); // TC-OPEN-7
    try {
      expect(ok(await call<Opening>(keeper, 'post', `${TST}submit/`)).approval!.steps).toHaveLength(
        1,
      );
      ok(await call(officer, 'post', `${TST}send-back/`, { comment: 'Again, with the In-Charge' }));
    } finally {
      set('br.enforce.incharge_opening', 'True');
    }
    ok(await call(keeper, 'post', `${TST}submit/`));
    expect(ok(await call<Opening>(incharge, 'post', `${TST}approve/`)).status).toBe('SUBMITTED');
    expect(ok(await call<Opening>(officer, 'post', `${TST}approve/`)).status).toBe('LOCKED');
    const held = facts<number[]>(`${BOSS}
from apps.inventory.models import InventoryBalance
print("E2E " + json.dumps([float(b.on_hand) for b in InventoryBalance.objects.filter(warehouse__code__endswith="TST", on_hand__gt=0).order_by("on_hand")]))`);
    expect(held).toEqual([120, 150, 712.5]);
    for (const r of [
      await put([{ item: ids.only, pool: 'PET', grade: 'NEW', qty: '9' }]),
      await call(keeper, 'post', `${TST}submit/`),
    ])
      expect([r.status, r.code]).toEqual([409, 'session_locked']);
    await keeper.goto('/br/opening');
    expect((await call(keeper, 'get', `/opening/${RB}/`)).status).toBe(404);

    // ORG-25: the opening stock is approved and the In-Charge has a number, so the Admin can turn the store live
    const live = '/offices/SSAE/WAY-TST/live/';
    expect((await call(officer, 'post', live)).status).toBe(403);
    const admin = await as(browser, 'br.admin', '/br/org');
    await admin.getByRole('button', { name: /\(TST\)/ }).dispatchEvent('click');
    const going = admin.getByRole('region', { name: 'Going live' });
    // TC-MEMO-1 to 3: without a memo number it stays closed; the number of another store is refused
    await expect(going.getByText('Ready', { exact: true })).toHaveCount(2);
    await expect(going.getByRole('button', { name: 'Turn the store live' })).toBeDisabled();
    expect((await call(admin, 'post', live)).status).toBe(409);
    await admin.goto('/br/settings/store');
    const memo = admin.locator('#s-num');
    await memo.getByLabel('Find a store or number').fill('WAY-TST');
    await expect(memo.getByText('No number yet')).toBeVisible();
    await memo.getByRole('button', { name: 'Set number SSAE/WAY-TST' }).click();
    const box = admin.getByRole('dialog');
    const parts = { Ministry: '54', Department: '01', 'Area code': '0000', Subject: '53' };
    for (const [part, value] of Object.entries(parts)) await box.getByLabel(part).fill(value);
    await box.getByLabel('File serial').fill('003');
    await box.getByLabel('Year file opened').fill('23');
    await box.getByLabel('Office', { exact: true }).fill('101'); // the first store has it
    await box.getByLabel('Reason').fill('given by BR');
    await box.getByRole('button', { name: 'Preview' }).click();
    await expect(box.getByRole('alert')).toContainText('belongs to');
    await expect(box.getByRole('button', { name: 'Save' })).toBeDisabled();
    await box.getByLabel('Office', { exact: true }).fill('৯৯৯');
    await box.getByRole('button', { name: 'Preview' }).click();
    await expect(box.getByText('৫৪.০১.০০০০.৯৯৯.৫৩.০০৩.২৩.১')).toBeVisible();
    await shot(admin, 'memo-preview');
    await box.getByRole('button', { name: 'Save' }).click();
    await expect(memo.getByText('54.01.0000.999.53.003.23')).toBeVisible();
    await admin.goto('/br/org');
    await admin.getByRole('button', { name: /\(TST\)/ }).dispatchEvent('click');
    await expect(going.getByText('Ready', { exact: true })).toHaveCount(3);
    await shot(admin, 'rows-go-live');
    await going.getByRole('button', { name: 'Turn the store live' }).click();
    await admin.getByRole('tooltip').getByRole('button', { name: 'Turn the store live' }).click();
    await expect(admin.getByText('The store is live')).toBeVisible();
    expect(ok(await call(admin, 'get', live)).status).toBe('LIVE');
  } finally {
    posts(false);
  }
});

test('TC-MAP-01 to 04, 07 and 09 to 12: layers, own figures, editing and who may edit', async ({
  browser,
}) => {
  const [first, second] = facts<number[][]>(`
import json
from apps.br_map import services
from apps.br_map.models import RailLine, Station, TrackSegment
n = lambda: [Station.objects.count(), RailLine.objects.count(), TrackSegment.objects.count()]
before = n(); services.import_demo_map(); print("E2E " + json.dumps([before, n()]))`);
  expect(second).toEqual(first);
  const keeper = await as(browser, 'sk.rb', '/br/map');
  type Layer = { type: string; features: { properties: Record<string, unknown> }[] };
  for (const kind of ['stations', 'lines', 'segments', 'offices', 'places']) {
    const layer = ok(await call<Layer>(keeper, 'get', `/map/layers/${kind}.geojson`));
    expect([layer.type, Array.isArray(layer.features)]).toEqual(['FeatureCollection', true]);
  }
  const helper = await as(browser, 'sk.kst', '/br/map');
  const offices = ok(await call<Layer>(helper, 'get', '/map/layers/offices.geojson')).features.map(
    (x) => x.properties,
  );
  const office = (key: string) => offices.find((o) => Object.values(o).includes(key))!;
  expect(office(KST).kpi).toBeTruthy();
  expect(office(RB).kpi ?? null).toBeNull();
  await helper.waitForLoadState('networkidle');
  await helper.getByPlaceholder(/^Search station or office/).fill('RB');
  await helper
    .getByRole('list', { name: 'Search results' })
    .getByRole('button', { name: /SSAE.WAY/ })
    .first()
    .click();
  const details = (p: Page) => p.getByRole('complementary', { name: 'Details' });
  await expect(details(helper).getByText(/outside your scope/)).toBeVisible();
  await expect(details(helper).getByText('Stock value')).toHaveCount(0);

  const open = async (p: Page) => {
    await p.goto('/br/map');
    await p.waitForLoadState('networkidle');
    await p.getByPlaceholder(/^Search station or office/).fill('Kushtia');
    await p
      .getByRole('list', { name: 'Search results' })
      .getByRole('button', { name: /Kushtia.*Station/ })
      .first()
      .click();
    await expect(details(p)).toBeVisible();
  };
  const admin = await as(browser, 'br.admin', '/br/map');
  const station = async () =>
    ok(await call<{ platforms: number | null; code: string }>(admin, 'get', '/map/stations/KST/'));
  const was = (await station()).platforms; // asks first: the call reloads the page once, for the token
  await open(admin);
  await details(admin).getByRole('button', { name: 'Edit' }).click();
  const drawer = admin.getByRole('dialog');
  await drawer.getByLabel('Platforms').fill('4');
  await drawer.getByRole('button', { name: 'Save' }).click();
  await expect(drawer).toBeHidden();
  expect((await station()).platforms).toBe(4);
  expect(lastAudit('br_map.station.updated')).toBeTruthy();
  ok(await call(admin, 'patch', '/map/stations/KST/', { platforms: was }));

  await admin.goto('/br/map');
  await admin.waitForLoadState('networkidle');
  await admin.waitForTimeout(2500);
  await admin.getByRole('button', { name: 'Add place' }).click();
  const canvas = admin.locator('canvas.maplibregl-canvas');
  await expect(canvas).toHaveCSS('cursor', 'crosshair'); // now the map waits for the click
  const box = (await canvas.boundingBox())!;
  await admin.mouse.click(box.x + box.width / 2, box.y + box.height * 0.73); // the delta: no pin there
  const name = `E2E gate ${Date.now().toString().slice(-6)}`;
  await drawer.getByLabel('Name (Bangla)').fill('পরীক্ষা গেট');
  await drawer.getByLabel('Name (English)').fill(name);
  await drawer.getByRole('button', { name: 'Save' }).click();
  await expect(details(admin).getByText(name).first()).toBeVisible();
  await shot(admin, 'rows-map-place');
  const place = ok(await call<Layer>(admin, 'get', '/map/layers/places.geojson')).features.find(
    (x) => x.properties.name_en === name,
  )!;
  ok(await call(admin, 'patch', `/map/places/${String(place.properties.id)}/`, { active: false }));

  const ranges = [
    { km_from: 0, km_to: 20, office: KST },
    { km_from: 10, km_to: 25, office: RB },
  ];
  const overlap = await call(admin, 'put', '/map/lines/L01/jurisdiction/', { ranges });
  expect(overlap.status).toBe(400);
  expect(overlap.text).toContain('overlap');

  await open(keeper);
  await expect(details(keeper).getByRole('button', { name: 'Edit' })).toHaveCount(0);
  expect((await call(keeper, 'patch', '/map/stations/KST/', { platforms: 9 })).status).toBe(403);
});

test('COMMS-3 to 5, 11 to 13: the cap, the provider without keys, the matrix, the bell, the log', async ({
  browser,
}) => {
  const admin = await as(browser, 'br.admin', '/br/dashboard');
  const [sent, queued] = facts<string[]>(`${BOSS}
from django.db import transaction
from apps.br_comms import services as comms
from apps.br_comms.models import EmailOutbox
with transaction.atomic():
    settings.set_value(boss, "br.email.daily_cap", comms.sent_today() + 1, organization=org)
    a = comms.send_email("e2e-a@pway.example", "E2E", "t"); b = comms.send_email("e2e-b@pway.example", "E2E", "t")
    print("E2E " + json.dumps([a.status, b.status]))
    transaction.set_rollback(True)`);
  expect([sent, queued]).toEqual(['SENT', 'QUEUED']);
  const refused = facts<string>(`${BOSS}
from django.test import override_settings
from apps.br_comms import services as comms
with override_settings(SMS_PROVIDER="cloudxino", SMS_API_KEY="", SMS_API_SECRET=""):
    try:
        row = comms.send_sms("01730000228", "x"); print("E2E " + json.dumps(str(getattr(row, "error", row))))
    except Exception as e:
        print("E2E " + json.dumps(str(e)))`);
  expect(refused).toContain('is not configured: set SMS_API_KEY, SMS_API_SECRET in .env');

  type Cell = { event_code: string; recipient_kind: string; channel: string; enabled: boolean };
  const cell = (enabled: boolean): Cell => ({
    event_code: 'br.user.created',
    recipient_kind: 'SUBJECT',
    channel: 'SMS',
    enabled,
  });
  const told = (n: string) =>
    facts<number>(`${BOSS}
from apps.br_comms.models import SmsOutbox
print("E2E", SmsOutbox.objects.filter(to__endswith="${n.slice(-10)}", text__contains="অ্যাকাউন্ট").count())`);
  // TC-MOBILE-10 as well: a person with a mobile number only, the link of the SMS, a password of their own
  const mobile = `0182${String(Date.now()).slice(-7)}`;
  const change = await call(admin, 'put', '/notify/matrix/', { cells: [cell(true)] });
  expect(change.status, change.text).toBe(200);
  try {
    inBackend(`${BOSS}
from apps.br_org import services_hrm
from apps.br_org.models import Designation
o = Office.objects.get(key="${KST}")
e = services_hrm.create_employee(office=o, name_bn="পরীক্ষা মোবাইল", name_en="Test Keeper ${mobile}", mobile="${mobile}", designation=Designation.objects.filter(organization=org, is_active=True).first(), actor=boss)
services_hrm.create_login(e, [BrRoleProfile.objects.get(role__code="SK-KST")], actor=boss)`);
    await expect.poll(() => told(mobile)).toBeGreaterThanOrEqual(1);
  } finally {
    ok(await call(admin, 'put', '/notify/matrix/', { cells: [cell(false)] }));
  }
  const person = await (await browser.newContext({ locale: 'en-US' })).newPage();
  await person.goto('/login/first');
  await loginInEnglish(person);
  await person.getByLabel('Mobile number').fill(mobile);
  const asked = Date.now() - 1000;
  await person.getByRole('button', { name: 'Send the code' }).click();
  await person.locator('.ant-otp input').first().waitFor();
  await enterCode(person, await codeFor(person, mobile, asked));
  const choose = async (password: string) => {
    await person.getByLabel('New password').fill(password);
    await person.getByLabel('The same again').fill(password);
    await person.getByRole('button', { name: 'Save and log in' }).click();
  };
  await choose(`Pway${mobile}Test`);
  await expect(person.getByText('Do not use your mobile number in the password.')).toBeVisible();
  await choose('Rail-Clip-7391');
  await expect(person).not.toHaveURL(/\/login/);
  await expect(person.getByRole('banner')).toBeVisible();
  await shot(person, 'rows-mobile-password');
  await person.context().close();
  inBackend(`${BOSS}
from apps.br_org import services_hrm
services_hrm.set_employee_active(Employee.objects.get(name_en="Test Keeper ${mobile}"), False, actor=boss)`);

  const store = await as(browser, 'ssae.rb', '/br/dashboard');
  const count = async () =>
    ok(await call<{ unread: number }>(store, 'get', '/notify/inbox/unread-count/')).unread;
  ok(await call(store, 'post', '/notify/inbox/read-all/'));
  expect(await count()).toBe(0);
  inBackend(`${BOSS}
from apps.br_comms.notify.services import emit
emit("br.opening.locked", office=Office.objects.get(key="${RB}"))`);
  await expect.poll(count).toBe(1);

  const reader = (on: boolean) =>
    inBackend(`${BOSS}
from core.rbac import services as rbac
role = BrRoleProfile.objects.get(role__code="SSAE-RB").role
codes = {p.code for p in role.permissions.all()} ${on ? '|' : '-'} {"br.notify.log"}
rbac.update_role(boss, role, {"permissions": sorted(codes)})`);
  reader(true);
  try {
    const log = ok(
      await call<{ results: { office_key: string }[] }>(store, 'get', '/notify/deliveries/'),
    );
    expect(new Set(log.results.map((r) => r.office_key))).toEqual(new Set([RB]));
  } finally {
    reader(false);
  }
});

test('TC-LIMIT-1 to 4: the Admin adds, changes and removes limits, copies them and brings in Excel', async ({
  browser,
}) => {
  const L = '/store-settings/limits/';
  const admin = await as(browser, 'br.admin', '/br/settings/store');
  const part = admin.locator('#s-lim');
  const box = admin.getByRole('dialog');
  const every = async () => ok(await call<Limit[]>(admin, 'get', L));
  const clean = async () => {
    for (const l of [
      ...(await every()),
      ...ok(await call<Limit[]>(admin, 'get', `${L}?office=${KST}`)),
    ])
      expect((await call(admin, 'delete', `${L}${l.id}/`)).status).toBe(204);
  };
  await clean();
  try {
    await admin.reload();
    // a post and an item, for every store
    await part.getByRole('button', { name: 'Add limit' }).click();
    await choose(box, 'For whom', 'Keyman');
    await choose(box, 'Search an item', CLIP, CLIP);
    await box.getByLabel('Per issue').fill('50');
    await box.getByLabel('Per month').fill('150');
    await box.getByRole('button', { name: 'Save' }).click();
    const keyman = part.getByRole('row', { name: /Keyman/ });
    await expect(keyman).toContainText('150');
    // one person and a category
    await part.getByRole('button', { name: 'Add limit' }).click();
    await choose(box, 'For whom', 'one person');
    await choose(box, 'Search a person', /Karim/, 'Karim');
    await choose(box, 'Limit for', 'A category');
    await choose(box, 'Choose a category', 'Petty Stock');
    await box.getByLabel('Per month').fill('90');
    await box.getByRole('button', { name: 'Save' }).click();
    const own = part.getByRole('row', { name: /one person/ });
    await expect(own).toContainText('90');
    await shot(admin, 'limits-every-store');
    // changed
    await keyman.getByRole('button', { name: 'Edit' }).click();
    await box.getByLabel('Per issue').fill('60');
    await box.getByRole('button', { name: 'Save' }).click();
    await expect(keyman).toContainText('60');
    // copied to a store: the person's own limit stays where it is
    await part.getByRole('button', { name: 'Copy to other SSAE/WAY' }).click();
    await box.getByRole('combobox', { name: 'Copy to' }).fill('KST'); // a multiple select stays open
    const stores = admin.locator('.ant-select-dropdown:visible .ant-select-item-option');
    await expect(stores).toHaveCount(1); // the list has been narrowed; a click before that is lost
    const taken = box.locator('.ant-select-selection-item');
    // a list that is drawn again while it filters can lose the click: click again only when it was lost
    await expect(async () => {
      if ((await taken.count()) === 0) await stores.filter({ hasText: KST }).click();
      await expect(taken).toContainText([KST], { timeout: 2_000 });
    }).toPass({ timeout: 20_000 });
    await box.getByText('Copy to other SSAE/WAY').click();
    await box.getByRole('button', { name: 'Copy', exact: true }).click();
    await expect(admin.getByText('Copied: 1 new, 0 replaced, 0 kept')).toBeVisible();
    // Excel out, and in again with one change
    const [file] = await Promise.all([
      admin.waitForEvent('download'),
      part.getByRole('button', { name: 'Download Excel' }).click(),
    ]);
    expect(file.suggestedFilename()).toBe('limits.xlsx');
    const code = (await every()).find((l) => l.post === 'KEYMAN')!.item_code;
    const head = [
      'store',
      'post',
      'person_mobile',
      'item_code',
      'category',
      'per_issue',
      'per_month',
    ];
    await part.getByRole('button', { name: 'Bring in Excel' }).click();
    const input = box.locator('input[type=file]');
    await input.setInputFiles(sheet([head, ['', 'KEYMAN', '', 'NO-SUCH', '', 1, 1]]));
    await expect(box.getByText('Row 2: no such item')).toBeVisible();
    await expect(box.getByRole('button', { name: 'Save these limits' })).toBeDisabled();
    await input.setInputFiles(
      sheet([head, ['', 'KEYMAN', '', code, '', 70, 150], ['', 'MATE', '', code, '', 200, 800]]),
    );
    await expect(box.getByText('1 new, 1 changed, 0 unchanged')).toBeVisible();
    await expect(box.getByText('60 → 70')).toBeVisible();
    await shot(admin, 'limits-excel-check');
    expect(await every()).toHaveLength(2); // nothing is saved yet
    await box.getByRole('button', { name: 'Save these limits' }).click();
    await expect(keyman).toContainText('70');
    await expect(part.getByRole('row', { name: /Mate/ })).toContainText('800');
    // removed
    await keyman.getByRole('button', { name: /^Remove/ }).click();
    await admin.locator('.ant-popconfirm').getByRole('button', { name: 'Remove' }).click();
    await expect(keyman).toHaveCount(0);
    expect(lastAudit('br_store.limit.removed')).toHaveProperty('before');
  } finally {
    await clean();
  }
});

test('COMMS-18 and 19: the Admin writes a push without values; a phone gets it in place of the SMS', async ({
  browser,
}) => {
  const admin = await as(browser, 'br.admin', '/br/settings/templates');
  await choose(admin, 'Event', 'Stock in approved', 'Stock in approved');
  await choose(admin, 'Channel', 'Push');
  await choose(admin, 'Language', 'English');
  await expect(admin.getByText(/A push shows on a locked phone/)).toBeVisible();
  const body = admin.getByLabel('Message', { exact: true });
  await expect(body).toHaveValue('One of your papers was answered.');
  await body.fill('{{ qty }} pieces approved');
  await admin.getByRole('button', { name: 'Save wording' }).click();
  await expect(admin.getByText(/it cannot name values of the paper/).last()).toBeVisible();
  await body.fill('A stock in was answered.');
  await admin.getByRole('button', { name: 'Save wording' }).click();
  await expect(admin.getByText('Your own wording', { exact: true })).toBeVisible();
  await shot(admin, 'push-wording');
  await admin.getByRole('button', { name: 'Back to default' }).click();
  await expect(admin.getByText('Default wording', { exact: true })).toBeVisible();

  const keeper = await as(browser, 'sk.rb', '/br/dashboard');
  type Sent = { event_code: string; channel: string; status: string };
  const tell = async () => {
    inBackend(`${BOSS}
from apps.br_comms.notify.services import emit
from core.accounts.models import User
emit("br.stock_in.approved", office=Office.objects.get(key="${RB}"), context={"subject_user_id": str(User.objects.get(username="sk.rb").pk)})`);
    const sent = ok(await call<{ results: Sent[] }>(keeper, 'get', '/notify/mine/?page_size=3'));
    return sent.results
      .filter((m) => m.event_code === 'br.stock_in.approved')
      .map((m) => `${m.channel} ${m.status === 'SKIPPED' ? 'no' : 'yes'}`);
  };
  const phone = { token: `e2e-${Date.now()}`, platform: 'android' };
  ok(await call(keeper, 'post', '/m/devices/', phone));
  try {
    expect((await tell()).sort()).toEqual(['IN_APP yes', 'PUSH yes', 'SMS no']);
    await admin.goto('/br/settings/notifications');
    await expect(admin.getByText(/Phones with the app: [1-9]/)).toBeVisible();
    await shot(admin, 'channel-state');
  } finally {
    expect((await call(keeper, 'delete', '/m/devices/', phone)).status).toBe(204);
  }
  expect((await tell()).slice(0, 2).sort()).toEqual(['IN_APP yes', 'SMS yes']);
});
