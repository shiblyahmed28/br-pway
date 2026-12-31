import { expect as check, test } from '@playwright/test';
import type { Browser, Page } from '@playwright/test';
import {
  as,
  call,
  choose,
  codeFor,
  facts,
  freshCodeLimit,
  inBackend,
  leave,
  pickItem,
  shot,
  upload,
} from './br-helpers';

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
  challan_no: string;
  lines: { id: string; item: string; qty: number; qty_short: number; qty_returned: number }[];
  inspection_required: boolean;
  inspection: { status: string } | null;
};
type Asked = { id: string; no: string; status: string; lines: { id: string; item: string }[] };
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
    request: request.id,
    source,
    lines: [{ request_line: request.lines[0]!.id, qty: String(qty) }],
    ...more,
  });
/** What the receiver counts for the only item of an order. */
const counted = (o: Order, good: number, reason = '') => ({
  lines: [{ line: o.lines[0]!.id, qty_good: String(good), reason }],
});
/** Put ready by the keeper of Kushtia and let go with the code of its SSAE. */
async function send(browser: Browser, id: string) {
  const keeper = await at(browser, 'sk.kst');
  freshCodeLimit(); // the minute between two codes
  const before = Date.now() - 1000;
  const asked = ok(
    await call<{ challenges: { incharge: { challenge_id: string } } }>(
      keeper,
      'post',
      `/transfer-orders/${id}/otp/`,
      { carrier: f.carrier },
    ),
  );
  const { challenge_id } = asked.challenges.incharge;
  const code = await codeFor(keeper, 'ssae.kst', before);
  const sent = ok(
    await call<Order>(keeper, 'post', `/transfer-orders/${id}/dispatch/`, {
      codes: { incharge: { challenge_id, code } },
    }),
  );
  expect(sent.stage).toBe('IN_TRANSIT');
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

test('TC-TRANSFER-5 and 9: 170 of 200 arrive, the AEN writes off the rest; core is closed', async ({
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
    await call<Order>(
      keeper,
      'post',
      `/transfer-orders/${made.id}/receive/`,
      counted(made, 170, 'Lost on the way'),
    ),
  );
  expect([got.stage, Number(got.lines[0]!.qty_short)]).toEqual(['SHORTAGE', 30]);
  expect(held('RB')).toBe(before + 170);
  await answer(officer, made.id);
  expect(ok(await call<Order>(keeper, 'get', `/transfer-orders/${made.id}/`)).stage).toBe('CLOSED');
});

test('TC-TRANSFER-17: the AEN asks for a store that is not live; the signed challan closes it', async ({
  browser,
}) => {
  const why = `First items ${Date.now().toString().slice(-6)}`;
  const officer = await as(browser, 'aen.rb', '/br/transfer');
  await officer.getByRole('button', { name: 'Request transfer' }).click();
  const form = officer.getByRole('dialog');
  await expect(form.getByText('SSAE/WAY-Kashiani')).toBeVisible();
  await expect(form.getByText(/not live yet/)).toBeVisible();
  await form.getByLabel('Why is it needed').fill(why);
  await pickItem(form, CLIP);
  await form.getByLabel('Quantity').fill('5');
  await form.getByRole('button', { name: 'Send request' }).click();
  await expect(officer.getByText(/Request written/)).toBeVisible();
  // a live store asks for itself, also when its officer calls the server
  const line = { item: f.clip, pool: 'PET', grade: 'NEW', qty: '5' };
  const live = await call(officer, 'post', '/transfer-requests/', {
    office: RB,
    reason: why,
    lines: [line],
  });
  expect(live.status).toBe(404);
  const found = ok(
    await call<{ results: (Asked & { reason: string })[] }>(officer, 'get', '/transfer-requests/'),
  ).results.find((r) => r.reason === why)!;
  const made = ok(
    await call<Order>(officer, 'post', '/transfer-orders/', {
      request: found.id,
      source: KST,
      lines: [{ request_line: found.lines[0]!.id, qty: '5', pool: 'PET' }],
    }),
  );
  const before = held('KST');
  await send(browser, made.id);
  const keeper = await as(browser, 'sk.kst', `/br/transfer/${made.id}`);
  await expect(keeper.getByRole('button', { name: 'Received', exact: true })).toBeHidden();
  await keeper.getByLabel('Photo or PDF of the signed challan').setInputFiles({
    name: 'signed.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.from('%PDF-1.4\n%%EOF\n'),
  });
  await expect(keeper.getByRole('button', { name: 'signed.pdf' })).toBeVisible();
  await keeper.getByRole('button', { name: 'Close the transfer' }).click();
  await expect(keeper.getByText('Done.')).toBeVisible();
  expect(ok(await call<Order>(keeper, 'get', `/transfer-orders/${made.id}/`)).stage).toBe('CLOSED');
  expect([held('KST'), held('KSNI')]).toEqual([before - 5, 0]);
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
    expect((await step(keeper, made.id, 'receive', counted(made, qty))).status).toBe(422);
    ok(await step(incharge, made.id, 'inspection/team', { team: [f.checker] }));
    return made;
  };
  const partial = await inspected(100);
  ok(
    await step(incharge, partial.id, 'inspection/report', {
      result: 'PARTIAL',
      report: 'Some are bent',
      lines: [{ line: partial.lines[0]!.id, accepted_qty: '70' }],
    }),
  );
  expect((await step(incharge, partial.id, 'inspection/approve', {})).status).toBe(403); // the writer
  try {
    set('br.transfer.inspect_approver_posts', '"SAEN"');
    expect((await step(officer, partial.id, 'inspection/approve', {})).status).toBe(403);
  } finally {
    set('br.transfer.inspect_approver_posts', '"AEN, SAEN"');
  }
  ok(await step(officer, partial.id, 'inspection/approve', {}));
  const over = await step(keeper, partial.id, 'receive', counted(partial, 80, 'x'));
  expect(over.status).toBe(422);
  const part = ok(await step(keeper, partial.id, 'receive', counted(partial, 70)));
  expect([part.stage, Number(part.lines[0]!.qty_returned)]).toEqual(['RECEIVED', 30]);

  const source = held('KST');
  const refused = await inspected(40);
  ok(
    await step(incharge, refused.id, 'inspection/report', {
      result: 'REJECTED',
      report: 'All bad',
    }),
  );
  ok(await step(officer, refused.id, 'inspection/approve', {}));
  const back = ok(await step(keeper, refused.id, 'receive', counted(refused, 0)));
  expect([
    back.stage,
    Number(back.lines[0]!.qty_returned),
    Number(back.lines[0]!.qty_short),
  ]).toEqual(['RETURNED', 40, 0]);
  expect(held('KST')).toBe(source);
  await keeper.goto(`/br/transfer/${refused.id}`);
  await expect(keeper.getByText(/sent back to the source/).first()).toBeVisible();
  await shot(keeper, 'rows-refused');
});

test('TC-TRANSFER-4, 13, 14: three items on one challan by the code of the SSAE, one arrives short', async ({
  browser,
}) => {
  // three items that Kushtia can spare
  const items = facts<{ id: string; pool: string; en: string }[]>(`
import json
from apps.br_org import services
from apps.br_org.models import Office
from apps.br_transfer.services import _spare_rows
from apps.inventory.models import StockGrade
from apps.masterdata.models import Item, Tracking
org, store = services.br_organization(), Office.objects.get(key="${KST}")
grade, found = StockGrade.objects.get(organization=org, code="NEW"), []
for item in Item.objects.filter(organization=org, is_active=True, tracking_mode=Tracking.BULK, base_uom__code="NOS").order_by("code"):
    rows = [r for r in _spare_rows(org, [store], item, grade, None) if r["spare"] >= 10]
    if rows and len(found) < 3:
        found.append({"id": str(item.pk), "pool": rows[0]["pool"], "en": item.name_en})
print("E2E " + json.dumps(found))`);
  expect(items).toHaveLength(3);
  const request = ok(
    await call<Asked>(await at(browser, 'ssae.rb'), 'post', '/transfer-requests/', {
      office: RB,
      reason: 'Three items on one challan',
      lines: items.map((x) => ({ item: x.id, pool: x.pool, grade: 'NEW', qty: '6' })),
    }),
  );
  const officer = await at(browser, 'aen.rb');
  await officer.goto('/br/transfer');
  await officer
    .getByRole('row', { name: new RegExp(request.no) })
    .getByRole('button', { name: 'Find stock' })
    .first()
    .click();
  const from = officer.getByRole('row', { name: /Kushtia/ }).first();
  await from.getByRole('button', { name: /Order|Partial/ }).click();
  const drawer = officer.getByRole('dialog');
  await expect(drawer.getByLabel(/^Quantity of/)).toHaveCount(3);
  for (const n of [0, 1, 2])
    await drawer
      .getByLabel(/^Quantity of/)
      .nth(n)
      .fill('6');
  await drawer.getByRole('button', { name: 'Place order' }).click();
  await expect(officer.getByText('Transfer ordered.')).toBeVisible();
  const id = facts<string>(`
import json
from apps.br_transfer.models import TransferOrderInfo
print("E2E " + json.dumps(str(TransferOrderInfo.objects.get(request_id="${request.id}").pk)))`);

  const sender = await at(browser, 'sk.kst');
  await sender.goto(`/br/transfer/${id}`);
  await choose(sender, 'Carrier', /./);
  freshCodeLimit();
  const before = Date.now() - 1000;
  await sender.getByRole('button', { name: /Items ready/ }).click();
  const code = await codeFor(sender, 'ssae.kst', before);
  const box = sender.getByLabel('Code of the SSAE');
  await box.fill(String((Number(code) + 1) % 1_000_000).padStart(6, '0'));
  await sender.getByRole('button', { name: 'Confirm' }).click();
  await expect(sender.getByRole('alert').first()).toBeVisible(); // a wrong code
  await box.fill(code);
  await sender.getByRole('button', { name: 'Confirm' }).click();
  await expect(sender.getByText('In transit').first()).toBeVisible();
  await expect(sender.getByRole('button', { name: 'Print challan' })).toBeVisible();
  await shot(sender, 'rows-three-items');

  const keeper = await at(browser, 'sk.rb');
  await keeper.goto(`/br/transfer/${id}`);
  const last = keeper.getByLabel(/: received good$/).nth(2);
  await expect(last).toHaveValue('6'); // what was sent is filled in
  await last.fill('4');
  await keeper
    .getByLabel(/: reason$/)
    .nth(2)
    .fill('Two missing');
  await keeper.getByRole('button', { name: 'Received', exact: true }).click();
  await expect(keeper.getByText(/Short or damaged: waiting/).first()).toBeVisible();
  const short = ok(await call<Order>(keeper, 'get', `/transfer-orders/${id}/`));

  await officer.goto('/br/approvals');
  const waiting = officer.getByRole('row', { name: new RegExp(short.challan_no) });
  await waiting.getByRole('button', { name: 'View' }).click();
  const paper = officer.locator('.ant-drawer').last();
  await expect(paper.getByText('Short', { exact: true })).toBeVisible();
  await expect(paper.getByText(/Two missing/)).toBeVisible();
  await paper.getByRole('button', { name: 'Approve' }).click();
  await expect(officer.getByText('Answered.').first()).toBeVisible();
  await keeper.reload();
  await expect(keeper.getByText('Closed', { exact: true }).first()).toBeVisible();
  const end = ok(await call<Order>(keeper, 'get', `/transfer-orders/${id}/`));
  expect(end.lines.map((l) => Number(l.qty_short))).toEqual([0, 0, 2]);
});

test('TC-PR-1 to 7: written, cut to 80, received in parts, refused above, sent back, closed', async ({
  browser,
}) => {
  const keeper = await at(browser, 'sk.rb');
  const store = await at(browser, 'ssae.rb'); // the In-Charge starts it, the keeper receives
  const officer = await at(browser, 'aen.rb');
  const den = await at(browser, 'den1.pey');
  const draft = async () =>
    ok(
      await call<Pr>(store, 'post', '/purchase-requisitions/', {
        office: RB,
        justification: `Rows ${Date.now()}`,
        lines: [{ item: f.clip, pool: 'PET', qty: '100', est_rate: '50' }],
      }),
    );
  const act = (who: Page, id: string, name: string, body: object = {}) =>
    call<Pr>(who, 'post', `/purchase-requisitions/${id}/${name}/`, body);
  const read = async (id: string) =>
    ok(await call<Pr>(keeper, 'get', `/purchase-requisitions/${id}/`));

  const own = { office: RB, justification: 'x', lines: [] };
  expect((await call(keeper, 'post', '/purchase-requisitions/', own)).status).toBe(403);
  const pr = await draft();
  expect([pr.status, Number(pr.est_total)]).toEqual(['DRAFT', 5000]);
  expect(ok(await act(store, pr.id, 'submit')).status).toBe('IN_APPROVAL');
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
  ok(await act(store, second.id, 'submit'));
  const back = ok(await act(officer, second.id, 'send-back', { comment: 'The rate is too low' }));
  expect([back.status, back.note]).toEqual(['DRAFT', 'The rate is too low']);
  ok(await act(store, second.id, 'submit'));
  ok(await act(officer, second.id, 'approve'));
  ok(await act(den, second.id, 'approve'));
  expect((await act(officer, second.id, 'close', { reason: 'x' })).status).toBe(403);
  expect(ok(await act(den, second.id, 'close', { reason: 'Not needed' })).status).toBe('CANCELLED');

  const other = await at(browser, 'sk.kst'); // the keeper of another store
  expect((await call(other, 'get', `/purchase-requisitions/${pr.id}/`)).status).toBe(404);
  expect((await call(other, 'get', '/purchase-requisitions/')).text).not.toContain(pr.no);
});

test('TC-PR-8 to 10: what runs short is offered, a missing rate goes to the CE, each step has its age', async ({
  browser,
}) => {
  const store = await as(browser, 'ssae.rb', '/br/pr');
  const lowItems = async () =>
    ok(
      await call<{ results: { item: string; pool: string; item_code: string; asked: number }[] }>(
        store,
        'get',
        `/purchase-requisitions/low-items/?office=${encodeURIComponent(RB)}`,
      ),
    ).results;
  // whichever runs short now: the tests before this one bring some items in
  const all = await lowItems();
  const {
    item,
    pool,
    item_code: code,
  } = all.find((x) => all.filter((y) => y.item === x.item).length === 1)!;
  const wanted = store.getByLabel(`Ask for ${code}`);
  await expect(wanted).not.toHaveValue('');
  await shot(store, 'rows-pr-low');
  // only this item: every other box is emptied
  const boxes = store.getByLabel(/^Ask for /);
  await expect(boxes.first()).toBeVisible();
  for (let n = 0; n < (await boxes.count()); n++) await boxes.nth(n).fill('');
  await wanted.fill('25');
  await store.getByLabel(`Rate ${code}`).fill('');
  await expect(store.getByText(/1 item\(s\) have no rate/)).toBeVisible();
  const why = `No rate known ${Date.now()}`;
  await store.getByLabel('Why buy these').fill(why);
  await store.getByRole('button', { name: 'Send to AEN/SAEN' }).click();
  await expect(store.getByText('Waits for the AEN/SAEN')).toBeVisible();
  await expect(store.getByText('No rate', { exact: true })).toBeVisible();
  await expect(store.getByText('Next: CE')).toBeVisible();
  const link = new URL(store.url()).pathname;
  for (const [user, next] of [
    ['aen.rb', 'Waits for the DEN'],
    ['den1.pey', 'Waits for the CE'],
    ['ce.west', 'Waits for supply'],
  ] as const) {
    const officer = await as(browser, user, link);
    await officer.getByRole('button', { name: 'Approve', exact: true }).click();
    await expect(officer.getByText(next)).toBeVisible();
  }
  await store.goto('/br/pr');
  const row = store.getByRole('row', { name: new RegExp(why) });
  await expect(row).toContainText('No rate: 1 item(s)');
  await expect(row).toContainText('Waits for supply · 0 day(s)');
  await row.getByText('Open').click();
  await expect(store.getByText('CE approved')).toBeVisible();
  await shot(store, 'rows-pr-steps');
  // what was asked for is taken off the next suggestion
  const after = (await lowItems()).find((x) => x.item === item && x.pool === pool);
  expect(after?.asked).toBeGreaterThanOrEqual(25);
});
