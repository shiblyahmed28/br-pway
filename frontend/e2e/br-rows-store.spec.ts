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

// The rows of docs/MANUALS.md on issues, receipts, requisitions, damage, moves, counts, scope and returns, walked by the
// signed-in demo people on the running stack. On the stack of `make e2e`, after the story of br-demo.spec.ts.
test.use({ actionTimeout: 15_000 });
const expect = check.configure({ timeout: 20_000 });
test.setTimeout(240_000);
test.beforeEach(freshCodeLimit);
test.afterAll(leave);

const RB = 'SSAE/WAY-RB';
const PDF = {
  name: 'c.pdf',
  mimeType: 'application/pdf',
  buffer: Buffer.from('%PDF-1.4\n%%EOF\n'),
};
const ok = <T>(r: { status: number; text: string; body: T }): T => {
  expect(r.status, r.text).toBeLessThan(300);
  return r.body;
};
type Line = Record<string, string | number | null>;
type Doc = {
  id: string;
  stage: string;
  state: string;
  status: string;
  number: string;
  challan_no: string;
  lines: Line[];
  [k: string]: unknown;
};
type Facts = { items: Record<string, string>; man: string; gang: string; work: string };

const CLIP = 'ইলাস্টিক রেল ক্লিপ ৯০ পাঃ এ';
const CHAIR = 'স্লাইড চেয়ার ৯০ পাঃ এ';
const PAD = 'কেন্টেভ বিয়ারিং প্লেট ৯০ পাঃ এ';
let f: Facts;
test.beforeAll(() => {
  f = facts<Facts>(`
import json
from apps.br_org.models import Employee
from apps.br_store.models import WorkType
from apps.br_org import services as org_services
from apps.masterdata.models import Item
org = org_services.br_organization()
man = Employee.objects.get(organization=org, user__username="01730000228")
print("E2E " + json.dumps({
  "items": {i.name_bn: str(i.pk) for i in Item.objects.filter(organization=org)},
  "man": str(man.pk), "gang": str(man.gang_id), "work": str(WorkType.objects.filter(organization=org, is_active=True).first().pk)}))`);
});

/** On hand at Rajbari of an item, by category, condition and state. */
const held = (item: string, pool: string, grade = 'NEW', status = 'AVAILABLE') =>
  facts<number>(`
from django.db.models import Sum
from apps.inventory.models import InventoryBalance
print("E2E", float(InventoryBalance.objects.filter(warehouse__code__endswith="RB", item__name_bn="${item}", pool__code="${pool}", grade__code="${grade}", status__code="${status}").aggregate(t=Sum("on_hand"))["t"] or 0))`);

/** A challan attached to a receipt that is still a draft: every kind but recovered material needs one. */
const attach = async (page: Page, id: string) => {
  const paper = await upload(page, '/attachments/', PDF, {
    owner_type: 'br_store.stockin',
    owner_id: id,
  });
  expect(paper.status).toBe(201);
};

const work = () => ({
  work_type: f.work,
  line_side: ['Up'],
  km_from: '299',
  km_to: '300',
  description: 'Rows of the manual tests',
});
const issue = (lines: [string, string, number][], recovery?: object) => ({
  office: RB,
  receiver: { kind: 'GANG_MEMBER', employee: f.man },
  request_via: 'PHONE',
  lines: lines.map(([item, pool, qty]) => ({
    item: f.items[item],
    pool,
    grade: 'NEW',
    qty: String(qty),
  })),
  work: { ...work(), ...recovery },
});
const people = {
  keeper: (b: Browser) => as(b, 'sk.rb', '/br/dashboard'),
  incharge: (b: Browser) => as(b, 'ssae.rb', '/br/dashboard'),
  aen: (b: Browser) => as(b, 'aen.rb', '/br/dashboard'),
};
type Who = Awaited<ReturnType<typeof as>>;
const answer = async (who: Who, document: string, action = 'APPROVE') => {
  const waiting = await call<{ results: { id: string; document_id: string }[] }>(
    who,
    'get',
    '/approvals/inbox/',
  );
  const row = waiting.body.results.find((r) => r.document_id === document);
  expect(row, 'the paper waits for this person').toBeTruthy();
  const res = await call(who, 'post', `/approvals/${row!.id}/act/`, { action, comment: 'ok' });
  expect(res.status, res.text).toBeLessThan(300);
};

test('TC-STORE-9, 10, 11, 12: within the limit, over it, both in one paper, and a wrong code', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const officer = await people.aen(browser);
  const before = held(CLIP, 'PET');
  const finish = async (id: string, wrongFirst = false) => {
    const asked = Date.now() - 1000;
    const sent = await call<{ challenges: Record<string, { challenge_id: string }> }>(
      keeper,
      'post',
      `/direct-out/${id}/otp/`,
    );
    expect(sent.status, sent.text).toBe(200);
    const real = await codeFor(keeper, 'ssae.rb', asked);
    const codes = (code: string) =>
      Object.fromEntries(
        Object.entries(sent.body.challenges).map(([role, c]) => [
          role,
          { challenge_id: c.challenge_id, code },
        ]),
      );
    if (wrongFirst) {
      const wrong = await call(keeper, 'post', `/direct-out/${id}/confirm/`, {
        codes: codes(real === '111111' ? '222222' : '111111'),
      });
      expect(wrong.status).toBeGreaterThanOrEqual(400);
      expect((await call<Doc>(keeper, 'get', `/direct-out/${id}/`)).body.stage).toBe('READY');
    }
    const done = await call<Doc>(keeper, 'post', `/direct-out/${id}/confirm/`, {
      codes: codes(real),
    });
    expect(done.status, done.text).toBe(200);
    expect(done.body.challan_no).toMatch(/\.53\.003\.23\.\d+$/);
  };
  const make = async (lines: [string, string, number][]) => {
    const made = await call<Doc>(keeper, 'post', '/direct-out/', issue(lines));
    expect(made.status, made.text).toBe(201);
    return (await call<Doc>(keeper, 'post', `/direct-out/${made.body.id}/submit/`)).body;
  };
  const small = await make([[CLIP, 'PET', 100]]);
  expect(small.stage).toBe('READY');
  await finish(small.id, true);
  expect(held(CLIP, 'PET')).toBe(before - 100);

  const large = await make([[CLIP, 'PET', 700]]);
  expect(large.stage).not.toBe('READY');
  await answer(officer, large.id);
  expect((await call<Doc>(keeper, 'get', `/direct-out/${large.id}/`)).body.stage).toBe('READY');
  await call(keeper, 'post', `/direct-out/${large.id}/cancel/`);

  const mixed = await make([
    [CLIP, 'PET', 700],
    [CHAIR, 'PET', 40],
  ]);
  expect(mixed.stage).toBe('READY'); // the 40 go on; the 700 wait in a paper of their own
  const all = (await call<{ results: Doc[] }>(keeper, 'get', '/direct-out/')).body.results;
  const child = all.find((d) => d.id !== mixed.id && /APPROV|TIER|LIMIT|WAIT/.test(d.stage));
  expect(child).toBeTruthy();
  for (const id of [mixed.id, child!.id]) await call(keeper, 'post', `/direct-out/${id}/cancel/`);
  // an expired code is refused as well
  const late = await make([[CHAIR, 'PET', 5]]);
  const asked = Date.now() - 1000;
  freshCodeLimit();
  inBackend(`
from datetime import timedelta
from django.db.models import F
from apps.br_comms.models import OtpChallenge
OtpChallenge.objects.filter(user__username="ssae.rb").update(created_at=F("created_at") - timedelta(minutes=15))`);
  const sent = await call<{ challenges: Record<string, { challenge_id: string }> }>(
    keeper,
    'post',
    `/direct-out/${late.id}/otp/`,
  );
  expect(sent.status, sent.text).toBe(200);
  const code = await codeFor(keeper, 'ssae.rb', asked);
  inBackend(`
from datetime import timedelta
from django.db.models import F
from apps.br_comms.models import OtpChallenge
OtpChallenge.objects.filter(user__username="ssae.rb").update(expires_at=F("expires_at") - timedelta(hours=1), created_at=F("created_at") - timedelta(hours=1))`);
  const codes = Object.fromEntries(
    Object.entries(sent.body.challenges).map(([r, c]) => [
      r,
      { challenge_id: c.challenge_id, code },
    ]),
  );
  const refused = await call(keeper, 'post', `/direct-out/${late.id}/confirm/`, { codes });
  expect(refused.status).toBeGreaterThanOrEqual(400);
  expect((await call<Doc>(keeper, 'get', `/direct-out/${late.id}/`)).body.stage).toBe('READY');
  await call(keeper, 'post', `/direct-out/${late.id}/cancel/`);
});

test('TC-STORE-15 and 16: a direct receipt has its value; a project needs its papers', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const incharge = await people.incharge(browser);
  const officer = await people.aen(browser);
  const before = held(CHAIR, 'PET');
  const receive = (kind: string, pool: string, header = {}) => ({
    office: RB,
    kind,
    header: {
      received_on: new Date().toISOString().slice(0, 10),
      from_whom: 'Rows',
      voucher_no: 'V-1',
      ...header,
    },
    lines: [{ item: f.items[CHAIR], pool, grade: 'NEW', qty: '10', rate: '25' }],
  });
  const direct = await call<Doc>(keeper, 'post', '/stock-in/', receive('DIRECT', 'PET'));
  expect(direct.status, direct.text).toBe(201);
  expect(Number(direct.body.total)).toBe(250);
  await attach(keeper, direct.body.id);
  await call(keeper, 'post', `/stock-in/${direct.body.id}/submit/`);
  await answer(incharge, direct.body.id);
  expect(held(CHAIR, 'PET')).toBe(before); // checked, not yet stock
  await answer(officer, direct.body.id);
  const posted = (await call<Doc>(keeper, 'get', `/stock-in/${direct.body.id}/`)).body;
  expect(posted.stage).toBe('POSTED');
  expect(posted.number).toBeTruthy();
  expect(held(CHAIR, 'PET')).toBe(before + 10);

  const project = await call<Doc>(
    keeper,
    'post',
    '/stock-in/',
    receive('PROJECT', 'SAR', {
      source: {
        title_bn: `প্রকল্প ${Date.now()}`,
        reference_no: 'C-1',
        date: new Date().toISOString().slice(0, 10),
      },
    }),
  );
  expect(project.status, project.text).toBe(201);
  const bare = await call(keeper, 'post', `/stock-in/${project.body.id}/submit/`);
  expect(bare.status).toBe(400);
  expect(bare.text).toContain('Attach at least one photo or PDF');
  await attach(keeper, project.body.id);
  const sar = held(CHAIR, 'SAR');
  expect((await call(keeper, 'post', `/stock-in/${project.body.id}/submit/`)).status).toBe(200);
  await answer(incharge, project.body.id);
  await answer(officer, project.body.id);
  expect(held(CHAIR, 'SAR')).toBe(sar + 10);
});

test('TC-STORE-17 and 18: 285 of the 300 came back; the reminder on the rest goes once', () => {
  // rolled back: the clock is moved four days on, and the demo data must not see it
  const [, once, again, told] = facts<number[]>(`
import json
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from apps.br_comms.models import Delivery
from apps.br_store.models import BrIssueInfo
from apps.br_store.services_in import remind_recovery
with transaction.atomic():
    BrIssueInfo.objects.update(recovery_reminded_at=None)
    later = timezone.now() + timedelta(days=4)
    n = lambda: Delivery.objects.filter(event_code="br.recovery.due").count()
    before = n()
    out = [remind_recovery(), remind_recovery(later), remind_recovery(later)]
    print("E2E " + json.dumps([*out, n() - before]))
    transaction.set_rollback(True)`);
  expect(once).toBeGreaterThanOrEqual(1);
  expect(again).toBe(0);
  expect(told).toBeGreaterThanOrEqual(1);
});

/** The code of the SSAE lets go what the keeper has put ready for a requisition. Returns the requisition. */
async function handOut(keeper: Page, id: string) {
  const asked = Date.now() - 1000;
  const sent = ok(
    await call<{ otp: { challenges: { incharge: { challenge_id: string } } } }>(
      keeper,
      'post',
      `/requisitions/${id}/otp/`,
    ),
  );
  const { challenge_id } = sent.otp.challenges.incharge;
  const code = await codeFor(keeper, 'ssae.rb', asked);
  return ok(
    await call<Doc>(keeper, 'post', `/requisitions/${id}/confirm/`, {
      codes: { incharge: { challenge_id, code } },
    }),
  );
}

test('TC-STORE-19, 20, 21 and TC-MOBILE-4: asked, cut, issued, collected, given back', async ({
  browser,
}) => {
  const asker = await as(browser, '01730000228', '/m', { width: 360, height: 740 });
  const keeper = await people.keeper(browser);
  const incharge = await people.incharge(browser);
  const made = await call<Doc>(asker, 'post', '/requisitions/', {
    office: RB,
    via: 'APP',
    collector: f.man,
    gang: f.gang,
    work: work(),
    lines: [{ item: f.items[CHAIR], qty: '20' }],
    send: true,
    client_key: `rows-${Date.now()}`,
  });
  expect(made.status, made.text).toBe(201);
  const path = `/requisitions/${made.body.id}/`;
  const cut = await call<Doc>(incharge, 'post', `${path}approve/`, { quantities: { '1': '12' } });
  expect(cut.status, cut.text).toBe(200);
  expect(Number(cut.body.lines[0]!.approved)).toBe(12);
  const before = held(CHAIR, 'PET') + held(CHAIR, 'PET', 'SH');
  expect((await call(keeper, 'post', `${path}confirm/`)).status).toBe(409); // nothing is ready yet
  expect((await call(keeper, 'post', `${path}ready/`)).status).toBe(200);
  const { number } = await handOut(keeper, made.body.id);
  expect(held(CHAIR, 'PET') + held(CHAIR, 'PET', 'SH')).toBe(before - 12);
  const stock = held(CHAIR, 'PET') + held(CHAIR, 'PET', 'SH');
  const back = (qty: string) =>
    call<Doc>(keeper, 'post', `${path}return/`, { line_no: 1, qty, reason: 'left over' });
  ok(await back('2'));
  const waits = async () =>
    ok(await call<{ results: Doc[] }>(keeper, 'get', '/returns/?stage=WAITING')).results.find(
      (x) => x.number === number && Number(x.qty) === 2,
    )!;
  expect(held(CHAIR, 'PET') + held(CHAIR, 'PET', 'SH')).toBe(stock); // it waits for the SSAE
  expect((await back('11')).status).toBe(400); // 10 are left to bring back
  await answer(incharge, (await waits()).id);
  expect(held(CHAIR, 'PET') + held(CHAIR, 'PET', 'SH')).toBe(stock + 2);

  // TC-MOBILE-4: one more piece, asked on the phone; the SSAE sends it back, the asker corrects, the SSAE agrees
  await asker.goto('/m/return');
  await asker
    .getByRole('button', { name: /^Return / })
    .first()
    .click();
  await asker.getByRole('textbox', { name: 'Quantity to return' }).fill('2');
  await asker.getByRole('button', { name: 'Tell the store' }).click();
  await expect(asker.getByText('The store was told.').first()).toBeVisible();
  await shot(asker, 'rows-return-asked');
  const phone = await waits();
  await answer(incharge, phone.id, 'RETURN');
  await asker.goto('/m/return');
  await expect(asker.getByText(/sent back for correction — ok/).first()).toBeVisible();
  await asker
    .getByRole('textbox', { name: /^Quantity to return / })
    .first()
    .fill('1');
  await asker.getByRole('button', { name: 'Send again' }).first().click();
  await expect(asker.getByRole('button', { name: 'Send again' })).toHaveCount(0);
  await answer(incharge, phone.id);
  expect(held(CHAIR, 'PET') + held(CHAIR, 'PET', 'SH')).toBe(stock + 3);
  await keeper.goto('/br/returns');
  await expect(
    keeper.getByRole('row', { name: new RegExp(number) }).filter({ hasText: 'Back in stock' }),
  ).toHaveCount(2);
  await shot(keeper, 'rows-returns');
});

test('TC-STORE-36: a direct stock out: unused items back, old material in, the rest is closed', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const incharge = await people.incharge(browser);
  const officer = await people.aen(browser);
  const before = held(CHAIR, 'PET');
  const made = ok(
    await call<Doc>(
      keeper,
      'post',
      '/direct-out/',
      issue([[CHAIR, 'PET', 10]], { expects_recovery: true, expected_recovery_qty: '10' }),
    ),
  );
  expect(ok(await call<Doc>(keeper, 'post', `/direct-out/${made.id}/submit/`)).stage).toBe('READY');
  const asked = Date.now() - 1000;
  const sent = ok(
    await call<{ challenges: { incharge: { challenge_id: string } } }>(
      keeper,
      'post',
      `/direct-out/${made.id}/otp/`,
    ),
  );
  const { challenge_id } = sent.challenges.incharge;
  const code = await codeFor(keeper, 'ssae.rb', asked);
  const { challan_no } = ok(
    await call<Doc>(keeper, 'post', `/direct-out/${made.id}/confirm/`, {
      codes: { incharge: { challenge_id, code } },
    }),
  );
  expect(held(CHAIR, 'PET')).toBe(before - 10);

  // 2 were not used: the keeper writes it on the page, the SSAE agrees
  await keeper.goto('/br/returns?tab=issue');
  await choose(keeper, 'Challan', challan_no);
  await choose(keeper, 'Item', /./);
  await keeper.getByRole('textbox', { name: 'Quantity', exact: true }).fill('2');
  await keeper.getByRole('button', { name: 'Send to the In-Charge' }).click();
  await expect(keeper.getByText(/^Sent to the Store In-Charge/)).toBeVisible();
  const paper = ok(
    await call<{ results: Doc[] }>(keeper, 'get', '/returns/?stage=WAITING'),
  ).results.find((x) => x.number === challan_no)!;
  await answer(incharge, paper.id);
  expect(held(CHAIR, 'PET')).toBe(before - 8);

  // 6 old ones came back from the line
  const old = held(CHAIR, 'SAR', 'US');
  const receipt = ok(
    await call<Doc>(keeper, 'post', '/stock-in/', {
      office: RB,
      kind: 'RECOVERED',
      header: { issue: made.id },
      lines: [{ item: f.items[CHAIR], pool: 'SAR', grade: 'US', qty: '6', rate: '' }],
    }),
  );
  ok(await call(keeper, 'post', `/stock-in/${receipt.id}/submit/`));
  await answer(incharge, receipt.id);
  await answer(officer, receipt.id);
  expect(held(CHAIR, 'SAR', 'US')).toBe(old + 6);

  // 2 are still open; the SSAE says why nobody will bring them
  await incharge.goto('/br/returns?tab=recovered');
  const row = incharge.getByRole('row', { name: new RegExp(challan_no) });
  for (const [cell, text] of [
    [5, '2'],
    [7, '6'],
    [8, '2'],
  ] as const)
    await expect(row.getByRole('cell').nth(cell)).toHaveText(new RegExp(`^${text}\\b`));
  await shot(incharge, 'rows-recovery');
  await row.getByRole('button', { name: 'Stop waiting' }).click();
  const dialog = incharge.getByRole('dialog');
  await expect(dialog.getByRole('button', { name: 'Stop waiting' })).toBeDisabled();
  await dialog.getByLabel('Reason').fill('Lost in the river');
  await dialog.getByRole('button', { name: 'Stop waiting' }).click();
  await expect(row).toHaveCount(0);
});

test('TC-STORE-37: two broken items with a photo in one report, written off by the AEN', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const officer = await people.aen(browser);
  const reason = `Fell off the wagon ${Date.now()}`;
  const before = [held(CHAIR, 'PET'), held(PAD, 'PET')];
  await keeper.goto('/br/returns?tab=damage');
  await keeper.getByRole('button', { name: 'Add an item' }).click();
  for (const [i, item] of [CHAIR, PAD].entries()) {
    const line = keeper.locator('.br-paper-line').nth(i);
    await pickItem(line, item);
    await choose(line, 'Category', 'Petty Stock');
    await line.getByRole('textbox', { name: 'Quantity' }).fill('1');
  }
  await keeper.getByRole('textbox', { name: 'What happened' }).fill(reason);
  await keeper.getByLabel('Photos or papers').setInputFiles(PDF);
  await shot(keeper, 'rows-damage-two');
  await keeper.getByRole('button', { name: 'Report', exact: true }).click();
  const row = keeper.getByRole('row', { name: new RegExp(reason) });
  await expect(row).toContainText('Waiting for approval');
  await expect(row).toContainText('1 file(s)');
  expect([held(CHAIR, 'PET'), held(PAD, 'PET')]).toEqual(before.map((x) => x - 1));
  const paper = ok(await call<{ results: Doc[] }>(keeper, 'get', '/damage/')).results.find(
    (x) => x.reason === reason,
  )!;
  await answer(officer, paper.id);
  await keeper.reload();
  await expect(row).toContainText('Written off');
});

test('TC-STORE-23 and 24: damage is blocked and written off or given back; a category move', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const officer = await people.aen(browser);
  const start = held(PAD, 'PET');
  const report = async () => {
    const res = await call<Doc>(keeper, 'post', '/damage/', {
      office: RB,
      lines: [{ item: f.items[PAD], pool: 'PET', grade: 'NEW', qty: '50' }],
      reason: 'Broken in the yard',
    });
    expect(res.status, res.text).toBe(201);
    return res.body.id;
  };
  const blocked = held(PAD, 'PET', 'NEW', 'DAMAGED');
  const gone = await report();
  expect(held(PAD, 'PET')).toBe(start - 50);
  expect(held(PAD, 'PET', 'NEW', 'DAMAGED')).toBe(blocked + 50);
  await answer(officer, gone);
  expect((await call<Doc>(keeper, 'get', `/damage/${gone}/`)).body.stage).toBe('WRITTEN_OFF');
  expect(held(PAD, 'PET', 'NEW', 'DAMAGED')).toBe(blocked);
  const kept = await report();
  await answer(officer, kept, 'REJECT');
  expect(held(PAD, 'PET')).toBe(start - 50);

  const sar = held(CHAIR, 'SAR');
  const imp = held(CHAIR, 'PET');
  const moved = await call<Doc>(keeper, 'post', '/pool-moves/', {
    office: RB,
    lines: [{ item: f.items[CHAIR], grade: 'NEW', from_pool: 'PET', to_pool: 'SAR', qty: '100' }],
    reason: 'Rows of the manual tests',
  });
  expect(moved.status, moved.text).toBe(201);
  expect(held(CHAIR, 'SAR')).toBe(sar); // it waits for the AEN
  await answer(officer, moved.body.id);
  const done = (await call<Doc>(keeper, 'get', `/pool-moves/${moved.body.id}/`)).body;
  expect(done.stage).toBe('POSTED');
  expect(done.challan_no).toMatch(/^CH\//); // a move between categories is no memo paper
  expect([held(CHAIR, 'SAR'), held(CHAIR, 'PET')]).toEqual([sar + 100, imp - 100]);
});

test('TC-STORE-25, 26, 27: a count is frozen, warns of movement, prints, and adjusts after approval', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const incharge = await people.incharge(browser);
  const officer = await people.aen(browser);
  await keeper.goto('/br/audit');
  await expect(keeper.getByRole('heading', { name: 'Physical audit' })).toBeVisible();
  await shot(keeper, 'rows-count');
  const stale = await call<{ results: Doc[] }>(keeper, 'get', '/audits/');
  for (const open of stale.body.results.filter((a) => a.stage === 'COUNTING'))
    await call(keeper, 'post', `/audits/${open.id}/cancel/`); // a count left open by an earlier run
  const start = await call<Doc>(keeper, 'post', '/audits/', {
    office: RB,
    team: 'SSAE, SK',
    pool: 'CON',
  });
  expect(start.status, start.text).toBe(201);
  const path = `/audits/${start.body.id}/`;
  const line = start.body.lines[0]!;
  const system = Number(line.system);
  const consumable = await call<Doc>(keeper, 'post', '/stock-in/', {
    office: RB,
    kind: 'DIRECT',
    header: {
      received_on: new Date().toISOString().slice(0, 10),
      from_whom: 'Rows',
      voucher_no: 'V-2',
    },
    lines: [{ item: String(line.item), pool: 'CON', grade: 'NEW', qty: '5', rate: '10' }],
  });
  expect(consumable.status, consumable.text).toBe(201);
  await attach(keeper, consumable.body.id);
  await call(keeper, 'post', `/stock-in/${consumable.body.id}/submit/`);
  await answer(incharge, consumable.body.id);
  await answer(officer, consumable.body.id);
  const warned = (await call<Doc>(keeper, 'get', path)).body.lines[0]!;
  expect(Number(warned.system)).toBe(system);
  expect(warned.moved).toBe(true);
  const sheet = await call(keeper, 'get', `${path}sheet/`);
  expect(sheet.status).toBe(200);
  expect(sheet.text.slice(0, 5)).toBe('%PDF-');
  const counted = await call(keeper, 'post', `${path}counts/`, {
    lines: start.body.lines.map((l, i) => ({
      line: l.id,
      counted: String(Number(l.system) - (i === 0 ? 10 : 0)),
      reason: i === 0 ? 'Spilled' : '',
    })),
  });
  expect(counted.status, counted.text).toBe(200);
  // a line that moved while it was counted, and differs, must be counted again: the paper is refused
  const refused = await call(keeper, 'post', `${path}submit/`);
  expect(refused.status).toBe(400);
  expect(refused.text).toContain('recount');
  ok(await call(keeper, 'post', `${path}cancel/`));
  const again = ok(
    await call<Doc>(keeper, 'post', '/audits/', { office: RB, team: 'SSAE, SK', pool: 'CON' }),
  );
  const sheetNow = again.lines[0]!;
  const startedAt = Number(sheetNow.system);
  expect(startedAt).toBe(system + 5);
  ok(
    await call(keeper, 'post', `/audits/${again.id}/counts/`, {
      lines: again.lines.map((l, i) => ({
        line: l.id,
        counted: String(Number(l.system) - (i === 0 ? 10 : 0)),
        reason: i === 0 ? 'Spilled' : '',
      })),
    }),
  );
  const submitted = await call<Doc>(keeper, 'post', `/audits/${again.id}/submit/`);
  expect(submitted.status, submitted.text).toBe(200);
  expect(submitted.body.stage).toBe('WAITING');
  const now = () =>
    facts<number>(`
from django.db.models import Sum
from apps.inventory.models import InventoryBalance
print("E2E", float(InventoryBalance.objects.filter(warehouse__code__endswith="RB", item_id="${line.item}", pool__code="CON", status__code="AVAILABLE").aggregate(t=Sum("on_hand"))["t"] or 0))`);
  const before = now();
  await answer(incharge, again.id);
  expect(now()).toBe(before);
  await answer(officer, again.id);
  expect((await call<Doc>(keeper, 'get', `/audits/${again.id}/`)).body.stage).toBe('POSTED');
  expect(now()).toBe(before - 10);
});

test('TC-STORE-28, 29, TC-SCOPE-01, 02: each sees the stock of the own stores only', async ({
  browser,
}) => {
  type Rows = { results: { office: string }[]; count: number };
  const keeper = await as(browser, 'sk.rb', '/br/stock');
  for (const name of [
    'Unrestricted',
    'Reserved',
    'Quality insp.',
    'Blocked',
    'Returns',
    'In transfer',
  ])
    await expect(keeper.getByRole('columnheader', { name }).first()).toBeVisible();
  await expect(keeper.getByText('Below reorder level').first()).toBeVisible();
  await shot(keeper, 'rows-stock-keeper');
  const text = async (who: Who, path: string) => (await call<Rows>(who, 'get', path)).text;
  const mine = await text(keeper, '/stock/');
  expect(mine).toContain('RB');
  expect(mine).not.toMatch(/SSAE\/WAY-(?!RB|রাজবাড়ী|Rajbari)/);
  const officer = await as(browser, 'aen.rb', '/br/stock');
  await officer.getByRole('combobox', { name: 'Store' }).first().click();
  await expect(officer.locator('.ant-select-dropdown:visible')).toContainText('Kushtia');
  await expect(officer.locator('.ant-select-dropdown:visible')).not.toContainText('Jashore');
  await officer.keyboard.press('Escape');
  expect(await text(officer, '/stock/')).not.toMatch(
    /SSAE\/WAY-(?!RB|KST|KSNI|TST|রাজবাড়ী|Rajbari|কুষ্টিয়া|Kushtia|কাশিয়ানী|Kashiani|পরীক্ষা|Test)/,
  );
  const outside = await call<Rows>(officer, 'get', '/stock/?office=SSAE/WAY-JS');
  expect(outside.status === 404 || !outside.text.includes('SSAE/WAY-JS')).toBe(true);
  await officer.goto('/br/stock/?office=JS');
  await officer.waitForLoadState('networkidle');
  await expect(officer.locator('main')).not.toContainText('Jashore');
  const away = facts<string>(`
from apps.br_org import services
from apps.br_org.models import Employee, Office
from apps.br_store import services_out
import inspect, json
from apps.br_store.models import BrIssueInfo
row = BrIssueInfo.objects.filter(document__warehouse__code__endswith="JS").first()
print("E2E " + json.dumps(str(row.document_id) if row else ""))`);
  // the posts of a sub-division do not open issue papers at all; a keeper of another store gets a 404 (below)
  if (away)
    expect([403, 404]).toContain((await call(officer, 'get', `/direct-out/${away}/`)).status);
  const lkm = await as(browser, 'sk.kst', '/br/dashboard');
  const own = (await call<{ results: Doc[] }>(keeper, 'get', '/direct-out/')).body.results[0]!;
  expect((await call(lkm, 'get', `/direct-out/${own.id}/`)).status).toBe(404);
});

test('TC-RETURN-02 to 05: the DEN opens a month again; it is sent again and both versions stay', async ({
  browser,
}) => {
  const incharge = await as(browser, 'ssae.rb', '/br/monthly');
  const den = await as(browser, 'den1.pey', '/br/approvals');
  const ask = async () => {
    await incharge.goto('/br/monthly');
    await incharge
      .getByRole('row', { name: /Locked/ })
      .first()
      .getByText('Open')
      .click();
    await incharge.getByRole('button', { name: 'Ask to re-open' }).click();
    await incharge.getByLabel('Why must it be opened?').fill('A challan was missed');
    await incharge.getByRole('button', { name: 'Send request' }).click();
    await expect(incharge.getByText('Re-open requested').first()).toBeVisible();
  };
  const reply = async (button: string) => {
    await den.goto('/br/approvals');
    const row = den.getByRole('row', { name: /return/i }).first();
    await row.getByText('View').click();
    const drawer = den.locator('.ant-drawer').last();
    await drawer.getByRole('textbox').fill('answered');
    await drawer.getByRole('button', { name: button, exact: true }).click();
    await expect(den.getByText('Answered.').first()).toBeVisible();
    await incharge.reload();
  };
  await ask();
  await reply('Reject');
  await expect(incharge.getByText('Locked').first()).toBeVisible();
  await ask();
  await reply('Approve');
  await expect(incharge.getByText('Re-opened').first()).toBeVisible();
  await shot(incharge, 'rows-reopened');

  // a stock out of that month still waits: it is shown with a link, and is not in the way (TC-RETURN-04)
  type Month = { id: string; year: number; month: number };
  const [month] = ok(
    await call<{ results: Month[] }>(incharge, 'get', '/monthly-returns/?status=REOPENED'),
  ).results;
  const last = new Date(Date.UTC(month!.year, month!.month, 0)).toISOString().slice(0, 10);
  const keeper = await people.keeper(browser);
  const late = { ...issue([[CHAIR, 'PET', 1]]), real_date: last, late_reason: 'Written late' };
  const open = ok(await call<Doc>(keeper, 'post', '/direct-out/', late));
  ok(await call<Doc>(keeper, 'post', `/direct-out/${open.id}/submit/`));
  const show = async (page: Page, status: RegExp) => {
    await page.goto('/br/monthly');
    await page
      .getByRole('row', { name: status })
      .first()
      .getByRole('button', { name: 'Open' })
      .click();
  };
  await show(keeper, /Re-opened/);
  const waits = keeper.getByRole('region', { name: 'Still waiting for this month' });
  await expect(waits.getByRole('link', { name: /^Stock out/ }).first()).toBeVisible();
  await shot(keeper, 'return-waiting');
  await keeper.getByRole('button', { name: 'Mark as checked' }).click();
  await expect(keeper.getByText('Checked').first()).toBeVisible({ timeout: 30_000 });

  // sent again: the first version is still there, as it was sent (TC-RETURN-03)
  await show(incharge, /Checked/);
  await incharge.getByRole('button', { name: 'Submit' }).click();
  const kept = incharge.getByRole('region', { name: 'Submitted versions' });
  await expect(kept.getByRole('row')).toHaveCount(3, { timeout: 30_000 });
  await expect(kept.getByText(/A challan was missed/)).toBeVisible();
  await expect(incharge.getByRole('region', { name: 'Still waiting for this month' })).toHaveCount(
    0,
  );
  for (const [version, name] of [
    [1, /-\d{4}-\d{2}\.pdf$/],
    [2, /-v2\.pdf$/],
  ] as const) {
    // by name: a browser without a PDF viewer also "downloads" the preview of the page, under a random name
    const [file] = await Promise.all([
      incharge.waitForEvent('download', {
        predicate: (d) => name.test(d.suggestedFilename()),
        timeout: 60_000, // the files are made once, after the submit
      }),
      kept.getByRole('button', { name: `PDF of version ${version}` }).click(),
    ]);
    expect(await file.failure()).toBeNull();
  }
  await shot(incharge, 'return-versions');
  await call(keeper, 'post', `/direct-out/${open.id}/cancel/`);
});

test('TC-DASH-03 and TC-SCHED-02: headquarters narrows to Kushtia; a keeper has no schedules', async ({
  browser,
}) => {
  const hq = await as(browser, 'adg.infra', '/br/dashboard');
  await hq.getByRole('button', { name: /Showing data of/ }).click();
  const drawer = hq.locator('.ant-drawer, .ant-modal, .ant-popover').last();
  await drawer
    .getByText(/Kushtia/)
    .last()
    .click();
  await drawer
    .getByRole('button', { name: 'Show' })
    .or(hq.getByRole('button', { name: 'Apply' }))
    .first()
    .click();
  await expect(hq.getByText(/Showing data of 1 store/)).toBeVisible();
  await shot(hq, 'rows-hq-helper');
  await expect(
    hq.locator('a[href*="SSAE%2FWAY-KST"], a[href*="SSAE/WAY-KST"]').first(),
  ).toBeVisible();
  const keeper = await as(browser, 'sk.rb', '/br/reports');
  await expect(keeper.getByRole('heading', { name: 'Reports', exact: true })).toBeVisible();
  await keeper.waitForLoadState('networkidle');
  await expect(keeper.getByText('Reports by e-mail')).toHaveCount(0);
});

test('TC-MOBILE-5 and 9: quick stock out with a code; a failed code does not hold stock twice', async ({
  browser,
}) => {
  const keeper = await as(browser, 'sk.rb', '/m/out', { width: 360, height: 740 });
  const before = held(CHAIR, 'PET');
  await keeper.getByLabel('Receiver').selectOption({ index: 1 });
  await keeper.getByRole('group', { name: 'What is it for' }).getByRole('button').first().click();
  await keeper.getByRole('button', { name: 'Next' }).click();
  await shot(keeper, 'rows-quick-out');
  await keeper.getByLabel('Item name or code').fill(CHAIR);
  await keeper.getByRole('list', { name: 'Items found' }).getByRole('button').first().click();
  await keeper.locator('.br-m-stepper input').first().fill('2');
  const open = () =>
    facts<number>(`
from apps.br_store.models import BrIssueInfo
from apps.inventory.models import StockReservation
print("E2E", StockReservation.objects.filter(state="ACTIVE", item__name_bn="${CHAIR}").count())`);
  const holds = open();
  await keeper.route('**/direct-out/*/otp/', (r) => r.fulfill({ status: 503, body: '{}' }), {
    times: 1,
  });
  const send = keeper.getByRole('button', { name: 'Send code and issue' });
  await send.click();
  await keeper.waitForTimeout(1500);
  expect(open()).toBe(holds + 1);
  const asked = Date.now() - 1000;
  await send.click();
  const code = await codeFor(keeper, 'ssae.rb', asked);
  expect(open()).toBe(holds + 1); // still one open issue
  await keeper.getByLabel('Code of the SSAE').fill(code);
  await keeper.getByRole('button', { name: 'Confirm' }).click();
  await expect(keeper.getByText(/\.53\.003\.23\.\d+/).first()).toBeVisible();
  await shot(keeper, 'rows-quick-out-done');
  expect(held(CHAIR, 'PET')).toBe(before - 2);
});

test('TC-STORE-31: a paper that was sent back is corrected on the page and sent again (BUG-210)', async ({
  browser,
}) => {
  const officer = await people.aen(browser);
  const keeper = await as(browser, 'sk.rb', '/br/dashboard');
  const made = ok(await call<Doc>(keeper, 'post', '/direct-out/', issue([[CLIP, 'PET', 700]])));
  ok(await call<Doc>(keeper, 'post', `/direct-out/${made.id}/submit/`));
  await answer(officer, made.id, 'RETURN');
  await keeper.goto('/br/out');
  const row = keeper.getByRole('row', { name: /Sent back or not sent yet/ });
  await expect(row).toContainText('Reason: ok');
  await row.getByRole('button', { name: 'Correct and send again' }).click();
  await expect(keeper.getByLabel('Quantity')).toHaveValue('700');
  await keeper.getByLabel('Quantity').fill('20');
  await keeper.locator('button:not(li button, td button)', { hasText: 'Issue with OTP' }).click();
  await expect(keeper.getByLabel('Code of the SSAE')).toBeVisible();
  const now = (await call<Doc>(keeper, 'get', `/direct-out/${made.id}/`)).body;
  expect(now.stage).toBe('READY'); // the same paper, within the limit now
  expect(Number(now.lines[0]!.qty)).toBe(20);
  await call(keeper, 'post', `/direct-out/${made.id}/cancel/`);
});

test('TC-STORE-33: a damage report that was sent back is corrected on the page and sent again', async ({
  browser,
}) => {
  const officer = await people.aen(browser);
  const keeper = await people.keeper(browser);
  const reason = `Bent in the yard ${Date.now()}`;
  const made = ok(
    await call<Doc>(keeper, 'post', '/damage/', {
      office: RB,
      lines: [{ item: f.items[CHAIR], pool: 'PET', grade: 'NEW', qty: '4' }],
      reason,
    }),
  );
  const blocked = held(CHAIR, 'PET', 'NEW', 'DAMAGED');
  await answer(officer, made.id, 'RETURN');
  expect(held(CHAIR, 'PET', 'NEW', 'DAMAGED')).toBe(blocked); // it stays blocked while it is corrected
  await keeper.goto('/br/returns?tab=damage');
  const row = keeper.getByRole('row', { name: new RegExp(reason) });
  await expect(row).toContainText('Answer: ok');
  await row.getByRole('button', { name: 'Correct' }).click();
  const quantity = keeper.getByRole('textbox', { name: 'Quantity' }); // not the one in the closed tab
  await expect(quantity).toHaveValue('4');
  await quantity.fill('3');
  await keeper.getByRole('button', { name: 'Send again' }).click();
  await expect(row).toContainText('Waiting');
  expect(held(CHAIR, 'PET', 'NEW', 'DAMAGED')).toBe(blocked - 1);
  await shot(keeper, 'rows-damage-corrected');
});

test('TC-STORE-34: a posted receipt is undone: the store asks, the AEN sends back, then agrees', async ({
  browser,
}) => {
  const officer = await people.aen(browser);
  const incharge = await people.incharge(browser);
  const keeper = await people.keeper(browser);
  const before = held(CHAIR, 'PET');
  const made = ok(
    await call<Doc>(keeper, 'post', '/stock-in/', {
      office: RB,
      kind: 'DIRECT',
      header: {
        received_on: new Date().toISOString().slice(0, 10),
        from_whom: 'Rows',
        voucher_no: 'V-34',
      },
      lines: [{ item: f.items[CHAIR], pool: 'PET', grade: 'NEW', qty: '6', rate: '25' }],
    }),
  );
  await attach(keeper, made.id);
  ok(await call(keeper, 'post', `/stock-in/${made.id}/submit/`));
  await answer(incharge, made.id);
  await answer(officer, made.id);
  expect(held(CHAIR, 'PET')).toBe(before + 6);
  const { number } = ok(await call<Doc>(keeper, 'get', `/stock-in/${made.id}/`));

  await keeper.goto('/br/in/list');
  const row = keeper.getByRole('row', { name: new RegExp(number) });
  await row.getByRole('button', { name: `Ask for reversal ${number}` }).click();
  await keeper.getByLabel('Why is it wrong?').fill('Counted twice');
  await keeper.getByRole('dialog').getByRole('button', { name: 'Send' }).click();
  await expect(keeper.getByRole('dialog')).toBeHidden();
  expect(held(CHAIR, 'PET')).toBe(before + 6); // nothing moves before the answer
  const asked = async () =>
    ok(
      await call<{ results: { id: string; paper_id: string; stage: string }[] }>(
        keeper,
        'get',
        '/reversals/',
      ),
    ).results.find((r) => r.paper_id === made.id)!;
  const request = await asked();
  await answer(officer, request.id, 'RETURN');

  await keeper.goto('/br/returns?tab=reversal');
  const again = keeper.getByRole('row', { name: new RegExp(number) });
  await expect(again).toContainText('Answer: ok');
  await again.getByRole('textbox').fill('Counted twice, see the challan');
  await again.getByRole('button', { name: 'Send again' }).click();
  await expect(again.getByRole('button', { name: 'Send again' })).toBeHidden();
  await answer(officer, request.id);
  expect(held(CHAIR, 'PET')).toBe(before);
  expect((await asked()).stage).toBe('DONE');
  await keeper.goto('/br/in/list');
  await expect(keeper.getByRole('row', { name: new RegExp(number) })).toContainText('Reversed by');
  await shot(keeper, 'rows-reversed');
});

test('TC-LIMIT-5, 6: a request above the limit goes to the AEN too; cut to the limit it does not', async ({
  browser,
}) => {
  const asker = await as(browser, '01730000228', '/m', { width: 360, height: 740 });
  const incharge = await people.incharge(browser);
  const officer = await people.aen(browser);
  const admin = await as(browser, 'br.admin', '/br/dashboard');
  const limit = ok(
    await call<{ id: string }>(admin, 'post', '/store-settings/limits/', {
      office: RB,
      employee: f.man,
      item: f.items[PAD],
      per_issue: '5',
    }),
  );
  const ask = async (qty: string) =>
    ok(
      await call<Doc>(asker, 'post', '/requisitions/', {
        office: RB,
        via: 'APP',
        collector: f.man,
        gang: f.gang,
        work: work(),
        lines: [{ item: f.items[PAD], qty }],
        send: true,
        client_key: `limit-${qty}-${Date.now()}`,
      }),
    );
  const state = async (id: string) =>
    (await call<Doc>(incharge, 'get', `/requisitions/${id}/`)).body.state;
  try {
    // the phone says it while the request is written
    await asker.goto('/m/new');
    await asker.getByRole('searchbox').fill(PAD);
    // by its name: the first button may still be of the list before the search
    await asker.getByRole('button', { name: `Add ${PAD}` }).click();
    await expect(asker.getByTestId('limit').first()).toContainText('Own limit: 5 per issue');
    await shot(asker, 'limit-phone');

    const above = await ask('8');
    await incharge.goto(`/br/requisitions?id=${above.id}`);
    await expect(incharge.getByTestId('limit')).toContainText('Own limit: 5 per issue');
    await expect(incharge.getByText('Above the limit: the AEN/SAEN decides too.')).toBeVisible();
    await shot(incharge, 'limit-requisition');
    await incharge.getByRole('button', { name: 'Approve', exact: true }).click();
    await expect(incharge.getByText('The SSAE agreed').first()).toBeVisible();
    expect(await state(above.id)).toBe('PENDING_APPROVAL');
    await answer(officer, above.id);
    expect(await state(above.id)).toBe('APPROVED');

    const cut = await ask('9');
    await incharge.goto(`/br/requisitions?id=${cut.id}`);
    await incharge.getByRole('button', { name: /^Cut to 5/ }).click();
    await incharge.getByRole('button', { name: 'Approve', exact: true }).click();
    await expect.poll(() => state(cut.id)).toBe('APPROVED'); // nobody else is asked
  } finally {
    await call(admin, 'delete', `/store-settings/limits/${limit.id}/`);
  }
});

/** Turns a setting for the whole organization; `null` gives back what the system ships with. */
const rule = (key: string, value: string | boolean | null) =>
  inBackend(`
from apps.br_org import services as org_services
from core.accounts.models import User
from core.settings_registry import registry, services
org = org_services.br_organization()
boss = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
value = ${value === null ? 'None' : typeof value === 'boolean' ? (value ? 'True' : 'False') : `"${value}"`}
services.set_value(boss, "${key}", registry.definition("${key}").default if value is None else value, organization=org)`);

test('TC-REQ-1 to 4: the mate asks, the SSAE approves, the keeper puts it ready, the code, the challan', async ({
  browser,
}) => {
  const mate = await as(browser, '01730000228', '/m/new', { width: 360, height: 740 });
  const incharge = await people.incharge(browser);
  const keeper = await people.keeper(browser);
  const officer = await people.aen(browser);
  const admin = await as(browser, 'br.admin', '/br/dashboard');
  // the mate may draw 2 of the pads; the chairs have no limit
  const limit = ok(
    await call<{ id: string }>(admin, 'post', '/store-settings/limits/', {
      office: RB,
      employee: f.man,
      item: f.items[PAD],
      per_issue: '2',
    }),
  );
  try {
    for (const [item, more] of [
      [PAD, 3],
      [CHAIR, 0],
    ] as const) {
      await mate.getByRole('searchbox').fill(item);
      await mate.getByRole('button', { name: `Add ${item}` }).click();
      for (let i = 0; i < more; i += 1)
        await mate.getByRole('button', { name: `More ${item}` }).click();
    }
    await mate.getByRole('button', { name: /Items chosen: 2/ }).click();
    await mate.getByRole('group', { name: 'What is it for' }).getByRole('button').first().click();
    await mate.getByRole('button', { name: 'Send request' }).click();
    await expect(mate.getByText('Waiting for the SSAE')).toBeVisible();
    const id = new URL(mate.url()).pathname.split('/').at(-1) ?? '';

    // the SSAE approves on the web page: the chairs go on, the pads wait for the AEN
    await incharge.goto(`/br/requisitions?id=${id}`);
    await incharge.getByRole('button', { name: 'Approve', exact: true }).click();
    const other = incharge.getByRole('button', { name: /· Approved$/ });
    await expect(other).toBeVisible();
    const waits = ok(await call<Doc>(incharge, 'get', `/requisitions/${id}/`));
    expect(waits.state).toBe('PENDING_APPROVAL');
    const [rest] = waits.split as { id: string; number: string; state: string }[];
    expect(rest?.state).toBe('APPROVED');
    await mate.reload();
    await expect(mate.getByText(/Waiting for the AEN\/SAEN/)).toBeVisible();
    await mate.getByRole('link', { name: /The other items are in/ }).click();
    await expect(mate.getByText('The store is preparing the items')).toBeVisible();

    // the keeper puts them ready; nothing has left the store yet
    const before = held(CHAIR, 'PET') + held(CHAIR, 'PET', 'SH') + held(CHAIR, 'SAR');
    await keeper.goto(`/br/requisitions?id=${rest!.id}`);
    await keeper.getByRole('button', { name: 'Items are ready, tell the requester' }).click();
    await expect(keeper.getByTestId('req-ready')).toBeVisible();
    await expect(keeper.getByRole('button', { name: 'Not my instruction' })).toHaveCount(0);
    await mate.reload();
    await expect(mate.getByText('Collect the items from the store')).toBeVisible();
    await shot(mate, 'req-ready-phone');

    // "not my instruction" puts them back; then ready again
    await incharge.goto(`/br/requisitions?id=${rest!.id}`);
    await incharge.getByRole('button', { name: 'Not my instruction' }).click();
    await incharge.getByRole('button', { name: 'OK' }).click();
    await expect(incharge.getByTestId('req-ready')).toHaveCount(0);
    await keeper.reload();
    await keeper.getByRole('button', { name: 'Items are ready, tell the requester' }).click();
    await expect(keeper.getByTestId('req-ready')).toBeVisible();

    const asked = Date.now() - 1000;
    await keeper.getByRole('button', { name: 'Issue with OTP' }).click();
    const box = keeper.getByLabel('Code of the SSAE');
    await box.fill('000000');
    await keeper.getByRole('button', { name: 'Confirm' }).click();
    await expect(keeper.getByText('The code is wrong.')).toBeVisible();
    await box.fill(await codeFor(keeper, 'ssae.rb', asked));
    await keeper.getByRole('button', { name: 'Confirm' }).click();
    await expect(keeper.getByTestId('challan-no')).toHaveText(/\.53\.003\.23\.\d+/);
    await shot(keeper, 'req-challan');
    const [paper] = await Promise.all([
      keeper.waitForEvent('download'),
      keeper.getByRole('button', { name: /Print/ }).last().click(),
    ]);
    expect(paper.suggestedFilename()).toMatch(/\.pdf$/);
    await keeper.getByRole('button', { name: 'Done' }).click();
    expect(held(CHAIR, 'PET') + held(CHAIR, 'PET', 'SH') + held(CHAIR, 'SAR')).toBe(before - 1);
    await mate.reload();
    await expect(mate.getByText('Issued', { exact: true })).toBeVisible();
    await shot(mate, 'req-issued-phone');
    expect(ok(await call<Doc>(keeper, 'get', `/requisitions/${id}/`)).state).toBe(
      'PENDING_APPROVAL',
    ); // still waits
    await answer(officer, id);

    // nobody else reads it: another store's keeper gets nothing
    const outsider = await as(browser, 'sk.kst', '/br/dashboard');
    expect((await call(outsider, 'get', `/requisitions/${id}/`)).status).toBe(404);
  } finally {
    await call(admin, 'delete', `/store-settings/limits/${limit.id}/`);
  }
});

test('TC-REQ-5: with the approval of the SSAE switched off a request goes straight to the store', async ({
  browser,
}) => {
  const mate = await as(browser, '01730000228', '/m', { width: 360, height: 740 });
  const ask = async () =>
    ok(
      await call<Doc>(mate, 'post', '/requisitions/', {
        office: RB,
        via: 'APP',
        gang: f.gang,
        work: work(),
        lines: [{ item: f.items[CHAIR], qty: '1' }],
        send: true,
        client_key: `switch-${Date.now()}`,
      }),
    );
  expect((await ask()).state).toBe('PENDING_APPROVAL');
  rule('br.enforce.incharge_req_issue', false);
  try {
    const straight = await ask();
    expect(straight.state).toBe('APPROVED');
    await mate.goto(`/m/requests/${straight.id}`);
    await expect(mate.getByText('The store is preparing the items')).toBeVisible();
    await expect(mate.getByText(/SSAE/)).toHaveCount(0);
  } finally {
    rule('br.enforce.incharge_req_issue', null);
  }
});

test('TC-MEMO-4 and 5: the register lists every number of the own stores and goes out as Excel', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  await keeper.goto('/br/memo-register');
  type Row = { number: string; year: number; office: string; kind: string; state: string };
  const list = async (page: Page, q = '') =>
    ok(
      await call<{ count: number; results: Row[] }>(
        page,
        'get',
        `/memo-register/?page_size=200${q}`,
      ),
    );
  const all = await list(keeper);
  expect(all.count).toBeGreaterThan(0);
  expect(new Set(all.results.map((r) => r.office))).toEqual(new Set(['SSAE/WAY-RB']));
  // the numbers start at 1 again each year, so a number is one paper only together with its year
  expect(new Set(all.results.map((r) => `${r.year} ${r.number}`)).size).toBe(all.results.length);
  const one = all.results.find((r) => r.kind === 'CHALLAN' && r.state === 'GIVEN')!;
  await choose(keeper, 'Year', new RegExp(`^(${one.year}|${one.year.toLocaleString('en')})$`));
  await keeper.getByLabel('Find a number or receiver').fill(one.number);
  await keeper.keyboard.press('Enter');
  const row = keeper
    .getByRole('row')
    .filter({ has: keeper.getByText(one.number, { exact: true }) });
  await expect(row).toContainText('Given');
  await shot(keeper, 'memo-register');
  const [paper] = await Promise.all([
    keeper.waitForEvent('download'),
    row.getByRole('button', { name: /Open paper/ }).click(),
  ]);
  expect(paper.suggestedFilename()).toBe(`${one.number}.pdf`);
  const [file] = await Promise.all([
    keeper.waitForEvent('download'),
    keeper.getByRole('button', { name: 'Download Excel' }).click(),
  ]);
  expect(file.suggestedFilename()).toBe('memo-register.xlsx');
  await choose(keeper, 'State', 'Cancelled');
  await expect(row).toHaveCount(0);
});

test('TC-CHALLAN-1 to 3: a second print is a copy, and the QR code shows that the paper is genuine', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  await keeper.goto('/br/memo-register');
  await choose(keeper, 'Paper', 'Challan');
  await choose(keeper, 'State', 'Given');
  const open = keeper.getByRole('button', { name: /Open paper/ }).first();
  await expect(open).toBeVisible();
  const number = await open.evaluate(
    (b) => /[\d.]*\.53\.003\.23\.\d+/.exec(b.closest('tr')!.textContent ?? '')![0],
  );
  const printed = () =>
    facts<{ key: string; copies: number; original: boolean; hidden: string[] }>(`
import json
from apps.br_reports.models import PaperPrint
from apps.br_reports import services_papers
from apps.br_store.models import MemoEntry
memo = MemoEntry.objects.filter(number="${number}").latest("year")  # the register shows the newest first
row = PaperPrint.objects.get(paper_id=memo.paper_id, kind="challan")
paper = services_papers._paper(row)
names = [paper["to"], *[p["name"] for _, p in paper["signers"]], *[x["name"] for x in paper["lines"]], *[x["words"] for x in paper["lines"]]]
print("E2E " + json.dumps({"key": row.key, "copies": row.copies, "original": bool(row.original_at), "hidden": [n for n in names if n]}))`);
  const print = () => Promise.all([keeper.waitForEvent('download'), open.click()]);
  await print();
  const first = printed();
  expect(first.original).toBe(true);
  await print();
  expect(printed()).toEqual({ ...first, copies: first.copies + 1 }); // the same key, one more copy

  // anybody with a phone: no sign-in
  const anybody = await (
    await browser.newContext({ viewport: { width: 390, height: 844 } })
  ).newPage();
  await anybody.goto(`/api/v1/br/verify/challan/${first.key}/`);
  await expect(anybody.getByRole('heading', { name: 'আসল চালান' })).toBeVisible();
  await expect(anybody.getByText('বহাল')).toBeVisible();
  const said = await anybody.locator('main').innerText();
  for (const name of first.hidden) expect(said).not.toContain(name);
  await shot(anybody, 'challan-check');
  await anybody.getByRole('link', { name: 'English' }).click();
  await expect(anybody.getByRole('heading', { name: 'Genuine challan' })).toBeVisible();
  await expect(anybody.getByText(number, { exact: true })).toBeVisible();
  const guessed = await anybody.goto(`/api/v1/br/verify/challan/${first.key.slice(0, -1)}/`);
  expect(guessed!.status()).toBe(404);
  await expect(anybody.getByRole('heading', { name: 'কাগজটি পাওয়া যায়নি' })).toBeVisible();
  await anybody.context().close();
});

test('TC-BRE-1 and 2: each category of the monthly return has its own paper, and the Excel five sheets', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const paper = (pool: string) =>
    keeper.waitForResponse((r) => r.url().includes('/file/?fmt=pdf') && r.url().includes(pool), {
      timeout: 60_000,
    });
  const first = paper('pool=IMP');
  await keeper.goto('/br/monthly');
  expect((await first).headers()['content-type']).toBe('application/pdf');
  await expect(keeper.getByRole('tab')).toHaveCount(5); // also a category with nothing in it
  const petty = paper('pool=PET');
  await keeper.getByRole('tab', { name: /Petty Stock/ }).click();
  expect((await petty).status()).toBe(200);
  await expect(keeper.getByTitle('Paper preview')).toBeVisible();
  await shot(keeper, 'return-category');
  const [file] = await Promise.all([
    keeper.waitForEvent('download', { timeout: 60_000 }),
    keeper.getByRole('button', { name: 'Excel', exact: true }).click(),
  ]);
  expect(file.suggestedFilename()).toMatch(/^BRE1730-.*\.xlsx$/);
});

test('TC-OUT-1: the SSAE says "not my instruction"; the issue is gone and the keeper is told', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const before = held(CHAIR, 'PET');
  const made = ok(await call<Doc>(keeper, 'post', '/direct-out/', issue([[CHAIR, 'PET', 3]])));
  ok(await call<Doc>(keeper, 'post', `/direct-out/${made.id}/submit/`));
  await keeper.goto('/br/out');
  const open = keeper.getByRole('region', { name: 'Issues in progress' });
  await expect(open.getByRole('row', { name: /· 3 / }).first()).toBeVisible();
  await expect(keeper.getByRole('button', { name: 'Not my instruction' })).toHaveCount(0);
  expect((await call(keeper, 'post', `/direct-out/${made.id}/deny/`)).status).toBe(403);

  const incharge = await people.incharge(browser);
  await incharge.goto('/br/out');
  const row = incharge.getByRole('row', { name: /· 3 / }).first();
  await shot(incharge, 'out-not-mine');
  await row.getByRole('button', { name: 'Not my instruction' }).click();
  await incharge.locator('.ant-popconfirm .ant-btn-primary').click();
  await expect(row).toHaveCount(0);
  expect((await call<Doc>(keeper, 'get', `/direct-out/${made.id}/`)).body.stage).toBe('CANCELLED');
  expect(held(CHAIR, 'PET')).toBe(before);
  const told = facts<number>(`
from apps.br_comms.models import Delivery
print("E2E", Delivery.objects.filter(event_code="br.direct_out.denied", recipient__username="sk.rb").count())`);
  expect(told).toBeGreaterThan(0);
});

test('TC-OUT-2: the setting says who answers first: never, or always the AEN/SAEN', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const send = async (qty: number) => {
    const made = ok(await call<Doc>(keeper, 'post', '/direct-out/', issue([[CLIP, 'PET', qty]])));
    const sent = ok(await call<Doc>(keeper, 'post', `/direct-out/${made.id}/submit/`));
    await call(keeper, 'post', `/direct-out/${made.id}/cancel/`);
    return sent.stage;
  };
  try {
    rule('br.approval.direct_out', 'never');
    expect(await send(700)).toBe('READY');
    rule('br.approval.direct_out', 'always');
    expect(await send(2)).toBe('WAITING_TIER');
    await keeper.goto('/br/out');
    await expect(keeper.getByText(/approves every direct stock out/)).toHaveCount(0); // nothing chosen yet
    await pickItem(keeper, CHAIR);
    await expect(keeper.getByText(/approves every direct stock out/)).toBeVisible();
    await expect(keeper.getByRole('button', { name: 'Send for approval' })).toBeVisible();
    await shot(keeper, 'out-always');
    await keeper.getByRole('button', { name: 'Clear the form' }).click();
  } finally {
    rule('br.approval.direct_out', null);
  }
  expect(await send(700)).toBe('WAITING_TIER');
});

test('TC-OUT-3: the code can come later, and the day the material left is kept', async ({
  browser,
}) => {
  freshCodeLimit();
  const keeper = await people.keeper(browser);
  await keeper.goto('/br/out');
  await keeper.waitForLoadState('networkidle');
  await keeper.getByRole('button', { name: 'Clear the form' }).click();
  await choose(keeper, 'Gang', /74/);
  await choose(keeper, 'Person', /Karim/);
  await pickItem(keeper, CHAIR);
  await keeper.getByLabel('Quantity').fill('4');
  await choose(keeper, 'Work type', /./);
  await keeper.getByLabel(/Description/).fill('Told on the phone yesterday');
  const day = new Date(Date.now() + 6 * 3600_000 - 24 * 3600_000).toISOString().slice(0, 10); // yesterday in Dhaka
  await keeper.getByLabel('Day the material left the store').fill(day);
  const before = Date.now() - 1000;
  await keeper.locator('button:not(li button, td button)', { hasText: 'Issue with OTP' }).click();
  await expect(keeper.getByText(/sent to the SSAE of the store/)).toBeVisible();
  const first = await codeFor(keeper, 'ssae.rb', before);
  await keeper.getByRole('button', { name: 'Later' }).click();
  await expect(keeper.getByLabel('Quantity')).toHaveValue('');
  const row = keeper.getByRole('row', { name: /· 4 / }).first();
  await expect(row).toContainText('Ready, waiting for the code');
  freshCodeLimit(); // the minute between two codes
  const asked = Date.now() - 1000;
  await row.getByRole('button', { name: 'Issue with OTP' }).click();
  let code = first; // the two messages come within a second of each other: wait for the second one
  await expect
    .poll(async () => (code = await codeFor(keeper, 'ssae.rb', asked)), { timeout: 20_000 })
    .not.toBe(first);
  await keeper.getByLabel('Code of the SSAE').fill(code);
  await keeper.getByRole('button', { name: 'Confirm' }).click();
  const challan = await keeper.getByTestId('challan-no').textContent();
  const kept = facts<string>(`
import json
from apps.br_store.models import BrIssueInfo
print("E2E " + json.dumps(BrIssueInfo.objects.get(challan_no="${challan}").real_date.isoformat()))`);
  expect(kept).toBe(day);
  await keeper.getByRole('button', { name: 'Done' }).click();
});

/** The stock in form, filled for one item with a challan; `day` as YYYY-MM-DD. */
async function fillReceipt(keeper: Page, item: string, qty: string, day?: string) {
  await keeper.goto('/br/in');
  await pickItem(keeper, item);
  await choose(keeper, 'Category', /Petty/); // the chair may only be held there
  await keeper.getByLabel('Qty').fill(qty);
  await keeper.getByLabel(/Unit rate/).fill('25');
  await keeper.getByLabel('Challan / voucher').setInputFiles(PDF);
  if (day) await keeper.getByLabel('Received on').fill(day);
}
const daysAgo = (days: number) =>
  new Date(Date.now() + 6 * 3600_000 - days * 24 * 3600_000).toISOString().slice(0, 10);

test('TC-IN-9 to 11: a late receipt asks why; the SSAE and the AEN read it and approve', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const before = held(CHAIR, 'PET');
  const why = `Challan came late ${Date.now()}`;
  await fillReceipt(keeper, CHAIR, '7', daysAgo(5));
  const send = keeper.getByRole('button', { name: 'Submit', exact: true });
  await send.click();
  await expect(keeper.getByText('Say why this is entered late.')).toBeVisible();
  await keeper.getByLabel('Reason for the late entry').fill(why);
  await expect(keeper.getByText(/The SSAE checks this, then the AEN/)).toBeVisible();
  await send.click();
  await expect(keeper.getByText('Sent for approval')).toBeVisible();
  await keeper.getByRole('button', { name: 'Done' }).click();
  for (const officer of [await people.incharge(browser), await people.aen(browser)]) {
    expect(held(CHAIR, 'PET')).toBe(before); // it waits, so it is not stock
    await officer.goto('/br/approvals');
    const row = officer.getByRole('row', { name: /Direct/ }).first();
    await row.getByRole('button', { name: 'View' }).click();
    const drawer = officer.locator('.ant-drawer').last();
    await expect(drawer.getByText(why)).toBeVisible();
    await drawer.getByRole('button', { name: 'Approve' }).click();
    await expect(officer.getByText('Answered.').first()).toBeVisible();
  }
  await expect.poll(() => held(CHAIR, 'PET')).toBe(before + 7);
  const days = facts<string[]>(`
import json
from apps.br_store.models import BrReceiptInfo
t = BrReceiptInfo.objects.get(late_reason="${why}").document.transaction
print("E2E " + json.dumps([t.real_date.isoformat(), t.counts_on.isoformat()]))`);
  expect(days[0]).toBe(daysAgo(5));
  expect([daysAgo(5), daysAgo(0)]).toContain(days[1]); // the second when that month is submitted already
});

test('TC-IN-12: with the AEN step off for this kind the SSAE is the last one', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  const incharge = await people.incharge(browser);
  const before = held(CHAIR, 'PET');
  rule('br.approval.direct_in', false);
  try {
    await fillReceipt(keeper, CHAIR, '3');
    await expect(
      keeper.getByText('The SSAE checks this. After that it counts as stock.'),
    ).toBeVisible();
    await keeper.getByRole('button', { name: 'Submit', exact: true }).click();
    await expect(keeper.getByText('Sent for approval')).toBeVisible();
    await incharge.goto('/br/approvals');
    await incharge
      .getByRole('row', { name: /Direct/ })
      .first()
      .getByRole('button', { name: 'Approve' })
      .click();
    await expect(incharge.getByText('Answered.').first()).toBeVisible();
    await expect.poll(() => held(CHAIR, 'PET')).toBe(before + 3);
  } finally {
    rule('br.approval.direct_in', null);
  }
});

test('TC-IN-13: a late stock out that yesterday could not bear is refused with the day', async ({
  browser,
}) => {
  const keeper = await people.keeper(browser);
  // what the store held at the end of yesterday, and the day a paper of yesterday counts on
  const [had, counts] = facts<[number, string]>(`
import json
from datetime import date
from apps.br_org.models import Office
from apps.br_store.services_dates import counting_day
from apps.inventory.selectors import balances_on, store_ledger
office, day = Office.objects.get(key="${RB}"), date.fromisoformat("${daysAgo(1)}")
rows = store_ledger([office.warehouse_id]).filter(item__name_bn="${CHAIR}", pool__code="PET", grade__code="NEW")
print("E2E " + json.dumps([float(sum(balances_on(rows, day).values())), counting_day(office, day).isoformat()]))`);
  const more = Math.ceil(had) + 1;
  const goods = ok(
    await call<Doc>(keeper, 'post', '/stock-in/', {
      office: RB,
      kind: 'DIRECT',
      header: { received_on: daysAgo(0), from_whom: 'Rows', voucher_no: 'V-13' },
      lines: [
        { item: f.items[CHAIR], pool: 'PET', grade: 'NEW', qty: String(more + 10), rate: '25' },
      ],
    }),
  );
  await attach(keeper, goods.id);
  ok(await call(keeper, 'post', `/stock-in/${goods.id}/submit/`));
  await answer(await people.incharge(browser), goods.id);
  await answer(await people.aen(browser), goods.id);

  await keeper.goto('/br/out');
  await keeper.waitForLoadState('networkidle');
  await keeper.getByRole('button', { name: 'Clear the form' }).click();
  await choose(keeper, 'Gang', /74/);
  await choose(keeper, 'Person', /Karim/);
  await pickItem(keeper, CHAIR);
  await keeper.getByLabel('Quantity').fill(String(more)); // today it is there, yesterday it was not
  await choose(keeper, 'Work type', /./);
  await keeper.getByLabel(/Description/).fill('More than there was');
  await keeper.getByLabel('Day the material left the store').fill(daysAgo(1));
  await keeper
    .locator('button:not(li button, td button)', { hasText: /Issue with OTP|Send for approval/ })
    .click();
  const refused = keeper.getByText(/this cannot have left it by then/);
  // on the first of a month yesterday may lie in a submitted month: then it counts today and nothing is wrong
  if (counts === daysAgo(1)) await expect(refused.first()).toBeVisible();
  else await expect(refused).toHaveCount(0);
  await keeper.goto('/br/out');
  await keeper.getByRole('button', { name: 'Clear the form' }).click();
});
