import { expect as check, test } from '@playwright/test';
import type { Browser, Page } from '@playwright/test';
import { as, call, facts, freshCodeLimit, inBackend, leave, shot, upload } from './br-helpers';

// The rows of docs/MANUALS.md on transfers (TC-TRANSFER) and purchase requisitions (TC-PR), by the signed-in demo people.
// On the stack of `make e2e`, after the story of br-demo.spec.ts. Settings that a test changes are put back.
test.use({ actionTimeout: 15_000 });
const expect = check.configure({ timeout: 20_000 });
test.setTimeout(240_000);
test.beforeEach(freshCodeLimit);
test.afterAll(leave);

const RB = 'SSAE/WAY-RB';
const KST = 'SSAE/WAY-KST';
const CLIP = 'ইলাস্টিক রেল ক্লিপ ৯০ পাঃ এ';
type Order = {
  id: string;
  stage: string;
  order_text_bn: string;
  shortage_qty: number;
  qty_returned: number;
  inspection_required: boolean;
  inspection: { status: string } | null;
};
type Asked = { id: string; no: string; status: string; lines: { id: string }[] };
type Pr = {
  id: string;
  no: string;
  status: string;
  note: string;
  est_total: number;
  can_approve: boolean;
  lines: { approved_qty: number | null; received_qty: number }[];
};
let f: { clip: string; carrier: string; checker: string };
test.beforeAll(() => {
  f = facts(`
import json
from apps.br_org.models import Employee
from apps.masterdata.models import Item
of = lambda code: str(Employee.objects.filter(office__key=code, is_active=True).exclude(name_en__startswith="Test Keeper").first().pk)
print("E2E " + json.dumps({"clip": str(Item.objects.get(name_bn="${CLIP}").pk), "carrier": of("${KST}"), "checker": of("${RB}")}))`);
});
const BOSS = `
from apps.br_org import services
from core.accounts.models import User
from core.settings_registry import services as settings
org = services.br_organization()
boss = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
`;
const set = (code: string, value: string) =>
  inBackend(`${BOSS}settings.set_value(boss, "${code}", ${value}, organization=org)`);
/** On hand of the clip at a store, in every category, of the good stock. */
const held = (office: string) =>
  facts<number>(`
from django.db.models import Sum
from apps.inventory.models import InventoryBalance
print("E2E", float(InventoryBalance.objects.filter(warehouse__code__endswith="${office}", item_id="${f.clip}", status__code="AVAILABLE").aggregate(t=Sum("on_hand"))["t"] or 0))`);
const at = (b: Browser, user: string) => as(b, user, '/br/dashboard');
const ok = <T>(r: { status: number; text: string; body: T }): T => {
  expect(r.status, r.text).toBeLessThan(300);
  return r.body;
};
const answer = async (who: Page, document: string, action = 'APPROVE') => {
  const waiting = ok(
    await call<{ results: { id: string; document_id: string }[] }>(who, 'get', '/approvals/inbox/'),
  );
  const row = waiting.results.find((r) => r.document_id === document);
  expect(row, 'the paper waits for this person').toBeTruthy();
  ok(await call(who, 'post', `/approvals/${row!.id}/act/`, { action, comment: 'ok' }));
};

const ask = async (who: Page, qty: number) =>
  ok(
    await call<Asked>(who, 'post', '/transfer-requests/', {
      office: RB,
      reason: 'Rows of the manual tests',
      lines: [{ item: f.clip, pool: 'PET', grade: 'NEW', qty: String(qty) }],
    }),
  );
const order = (who: Page, request: Asked, source: string, qty: number, more = {}) =>
  call<Order>(who, 'post', '/transfer-orders/', {
    request_line: request.lines[0]!.id,
    source,
    qty: String(qty),
    ...more,
  });
/** Dispatched by the keeper of Kushtia and released by its In-Charge when the switch asks for it. */
async function send(browser: Browser, id: string) {
  const keeper = await at(browser, 'sk.kst');
  const sent = ok(
    await call<Order>(keeper, 'post', `/transfer-orders/${id}/dispatch/`, { carrier: f.carrier }),
  );
  if (sent.stage === 'WAITING_DISPATCH') await answer(await at(browser, 'ssae.kst'), id);
  expect(ok(await call<Order>(keeper, 'get', `/transfer-orders/${id}/`)).stage).toMatch(
    /IN_TRANSIT|INSPECTION/,
  );
}

test('TC-TRANSFER-3 and 7: the order of an AEN, Jashore only by the DEN, and who sees it', async ({
  browser,
}) => {
  const store = await at(browser, 'ssae.rb');
  const officer = await at(browser, 'aen.rb');
  const request = await ask(store, 20);
  expect(request.no).toMatch(/^TRQ/);
  const own = ok(await order(officer, request, KST, 10));
  expect(own.order_text_bn).toContain('১০');
  expect(own.order_text_bn).not.toMatch(/[0-9]/);
  const away = await order(officer, request, 'SSAE/WAY-JS', 5);
  expect(away.status).toBeGreaterThanOrEqual(400);
  expect(away.text).toMatch(/DEN/);
  const den = await at(browser, 'den1.pey');
  const across = await order(den, request, 'SSAE/WAY-JS', 5);
  if (across.status === 422 || across.status === 400) expect(across.text).toMatch(/stock|enough/i);
  // the keeper of Kushtia has no part in Jashore to Rajbari
  const other = await at(browser, 'sk.kst');
  if (across.status < 300) {
    expect((await call(other, 'get', `/transfer-orders/${across.body.id}/`)).status).toBe(404);
    ok(await call(den, 'post', `/transfer-orders/${across.body.id}/cancel/`));
  }
  expect(across.status, across.text).toBeLessThan(300);
  ok(await call(officer, 'post', `/transfer-orders/${own.id}/cancel/`));
});

test('TC-TRANSFER-5 and 9: 170 of 200 arrive, the rest is written off by both; core is closed', async ({
  browser,
}) => {
  const officer = await at(browser, 'aen.rb');
  const keeper = await at(browser, 'sk.rb');
  const made = ok(await order(officer, await ask(await at(browser, 'ssae.rb'), 200), KST, 200));
  const core = facts<string>(`
import json
from apps.br_transfer.models import TransferOrderInfo
print("E2E " + json.dumps(str(TransferOrderInfo.objects.get(pk="${made.id}").transfer_id)))`);
  for (const [user, step] of [
    ['sk.kst', 'dispatch'],
    ['ssae.kst', 'dispatch'],
    ['sk.rb', 'receive'],
  ] as const) {
    const res = await call(
      await at(browser, user),
      'post',
      `/../stock-transfers/${core}/${step}/`,
      {},
    );
    expect(res.status, `${user} ${step}`).toBe(403);
  }
  const before = held('RB');
  await send(browser, made.id);
  const got = ok(
    await call<Order>(keeper, 'post', `/transfer-orders/${made.id}/receive/`, {
      qty_received: '170',
      shortage_reason: 'Lost on the way',
    }),
  );
  expect([got.stage, Number(got.shortage_qty)]).toEqual(['SHORTAGE', 30]);
  expect(held('RB')).toBe(before + 170);
  await answer(await at(browser, 'ssae.kst'), made.id);
  await answer(officer, made.id);
  expect(ok(await call<Order>(keeper, 'get', `/transfer-orders/${made.id}/`)).stage).toBe('CLOSED');
});

test('TC-TRANSFER-6, 10, 11: inspection holds the receipt; a refusal sends the goods back', async ({
  browser,
}) => {
  const officer = await at(browser, 'aen.rb');
  const incharge = await at(browser, 'ssae.rb');
  const keeper = await at(browser, 'sk.rb');
  const step = (who: Page, id: string, name: string, body: object) =>
    call<Order>(who, 'post', `/transfer-orders/${id}/${name}/`, body);
  const inspected = async (qty: number) => {
    const made = ok(await order(officer, await ask(incharge, qty), KST, qty, { inspection: true }));
    expect(made.inspection_required).toBe(true);
    await send(browser, made.id);
    expect((await step(keeper, made.id, 'receive', { qty_received: String(qty) })).status).toBe(
      422,
    );
    ok(await step(incharge, made.id, 'inspection/team', { team: [f.checker] }));
    return made.id;
  };
  const partial = await inspected(100);
  ok(
    await step(incharge, partial, 'inspection/report', {
      result: 'PARTIAL',
      report: 'Some are bent',
      accepted_qty: '70',
    }),
  );
  expect((await step(incharge, partial, 'inspection/approve', {})).status).toBe(403); // the writer
  try {
    set('br.transfer.inspect_approver_posts', '"SAEN"');
    expect((await step(officer, partial, 'inspection/approve', {})).status).toBe(403);
  } finally {
    set('br.transfer.inspect_approver_posts', '"AEN, SAEN"');
  }
  ok(await step(officer, partial, 'inspection/approve', {}));
  const over = await step(keeper, partial, 'receive', { qty_received: '80', shortage_reason: 'x' });
  expect(over.status).toBe(422);
  const part = ok(await step(keeper, partial, 'receive', { qty_received: '70' }));
  expect([part.stage, Number(part.qty_returned)]).toEqual(['RECEIVED', 30]);

  const source = held('KST');
  const refused = await inspected(40);
  ok(await step(incharge, refused, 'inspection/report', { result: 'REJECTED', report: 'All bad' }));
  ok(await step(officer, refused, 'inspection/approve', {}));
  const back = ok(await step(keeper, refused, 'receive', { qty_received: '0' }));
  expect([back.stage, Number(back.qty_returned), Number(back.shortage_qty)]).toEqual([
    'RETURNED',
    40,
    0,
  ]);
  expect(held('KST')).toBe(source);
  await keeper.goto(`/br/transfer/${refused}`);
  await expect(keeper.getByText(/sent back to the source/).first()).toBeVisible();
  await shot(keeper, 'rows-refused');
});

test('TC-PR-1 to 7: written, cut to 80, received in parts, refused above, sent back, closed', async ({
  browser,
}) => {
  const keeper = await at(browser, 'sk.rb');
  const officer = await at(browser, 'aen.rb');
  const den = await at(browser, 'den1.pey');
  const draft = async () =>
    ok(
      await call<Pr>(keeper, 'post', '/purchase-requisitions/', {
        office: RB,
        justification: `Rows ${Date.now()}`,
        lines: [{ item: f.clip, pool: 'PET', qty: '100', est_rate: '50' }],
      }),
    );
  const act = (who: Page, id: string, name: string, body: object = {}) =>
    call<Pr>(who, 'post', `/purchase-requisitions/${id}/${name}/`, body);
  const read = async (id: string) =>
    ok(await call<Pr>(keeper, 'get', `/purchase-requisitions/${id}/`));

  const pr = await draft();
  expect([pr.status, Number(pr.est_total)]).toEqual(['DRAFT', 5000]);
  expect(ok(await act(keeper, pr.id, 'submit')).status).toBe('IN_APPROVAL');
  ok(await act(officer, pr.id, 'approve', { quantities: { '1': '80' } }));
  const approved = ok(await act(den, pr.id, 'approve'));
  expect(approved.status).toBe('APPROVED_AWAITING_SUPPLY');
  expect(Number(approved.lines[0]!.approved_qty)).toBe(80);

  const receive = async (qty: number) => {
    const made = await call<{ id: string }>(keeper, 'post', '/stock-in/', {
      office: RB,
      kind: 'AGAINST_PR',
      header: {
        received_on: new Date().toISOString().slice(0, 10),
        from_whom: 'Rows',
        voucher_no: 'V-3',
        pr_ref: pr.no,
      },
      lines: [{ item: f.clip, pool: 'PET', grade: 'NEW', qty: String(qty), rate: '50' }],
    });
    if (made.status >= 300) return made;
    const paper = await upload(
      keeper,
      '/attachments/',
      { name: 'c.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4\n%%EOF\n') },
      { owner_type: 'br_store.stockin', owner_id: made.body.id },
    );
    expect(paper.status).toBe(201);
    const sent = await call<{ id: string }>(keeper, 'post', `/stock-in/${made.body.id}/submit/`);
    if (sent.status < 300)
      for (const user of ['ssae.rb', 'aen.rb']) await answer(await at(browser, user), made.body.id);
    return sent;
  };
  ok(await receive(50));
  expect((await read(pr.id)).status).toBe('PARTLY_RECEIVED');
  await keeper.goto('/br/pr');
  const row = keeper.getByRole('row', { name: new RegExp(pr.no) });
  await expect(row).toContainText('Partly received');
  await expect(row).toContainText(/6[23]\s?%/);
  await shot(keeper, 'rows-pr-part');
  const over = await receive(31);
  expect(over.status).toBeGreaterThanOrEqual(400);
  expect(over.text).toContain('More than is still approved');
  ok(await receive(30));
  expect((await read(pr.id)).status).toBe('CLOSED');
  await keeper.goto('/br/pr');
  await expect(keeper.getByRole('row', { name: new RegExp(pr.no) })).toContainText('100');

  const second = await draft();
  ok(await act(keeper, second.id, 'submit'));
  const back = ok(await act(officer, second.id, 'send-back', { comment: 'The rate is too low' }));
  expect([back.status, back.note]).toEqual(['DRAFT', 'The rate is too low']);
  ok(await act(keeper, second.id, 'submit'));
  ok(await act(officer, second.id, 'approve'));
  ok(await act(den, second.id, 'approve'));
  expect((await act(officer, second.id, 'close', { reason: 'x' })).status).toBe(403);
  expect(ok(await act(den, second.id, 'close', { reason: 'Not needed' })).status).toBe('CANCELLED');

  const other = await at(browser, 'sk.kst'); // the keeper of another store
  expect((await call(other, 'get', `/purchase-requisitions/${pr.id}/`)).status).toBe(404);
  expect((await call(other, 'get', '/purchase-requisitions/')).text).not.toContain(pr.no);
});
