import { expect, test } from '@playwright/test';
import type { Browser, Page } from '@playwright/test';
import {
  as,
  call,
  choose,
  codeFor,
  freshCodeLimit,
  inBackend,
  leave,
  pickItem,
  shot,
  speak,
} from './br-helpers';

// Prompt 10.2: steps 1 to 12 of the demo script (docs/MANUALS.md), clicked as the people of the story.
// The people play at Rajbari and Kushtia (`--profile e2e`); the quantities are those of the story.
// Codes come from the local Mailpit and, for the mate, from the mock SMS outbox.
test.use({ actionTimeout: 15_000 });
test.setTimeout(240_000);

const WIDE = { width: 1366, height: 900 };
const PHONE = { width: 360, height: 740 };
const ERC = 'ইলাস্টিক রেল ক্লিপ ৯০ পাঃ এ';
const LINER = 'জি এফ এন লাইনার ৯০ পাঃ এ';
const PLATE = 'ফিস প্লেট ৭৫ পাঃ এ';
const BOLT = 'ফিস বোল্টস ৭৫ পাঃ এ';

test.beforeAll(freshCodeLimit);

/** What the database says, for the ends of the story that no single page shows. */
const ask = (python: string) => {
  const line = inBackend(python)
    .split('\n')
    .find((l) => l.startsWith('E2E '));
  if (line === undefined) throw new Error('the backend gave no answer');
  return line.slice(4).trim();
};
/** Pieces of an item at Rajbari, all categories; `more` narrows by category and condition. */
const atMain = (item: string, more = '') =>
  Number(
    ask(`
from django.db.models import Sum
from apps.inventory.models import InventoryBalance
rows = InventoryBalance.objects.filter(warehouse__code__endswith="RB", item__name_bn="${item}"${more})
print("E2E", rows.aggregate(t=Sum("on_hand"))["t"] or 0)`),
  );

/** The kinds of the files on the newest mail to the person that has any. */
async function filesMailedTo(page: Page, user: string): Promise<string[]> {
  const mailpit = process.env.MAILPIT_URL ?? 'http://mailpit:8025';
  const found = await page.request.get(`${mailpit}/api/v1/search?query=to:${user}@&limit=20`);
  const { messages } = (await found.json()) as { messages: { ID: string; Attachments: number }[] };
  const mail = messages.find((m) => m.Attachments > 0);
  if (!mail) return [];
  const whole = await page.request.get(`${mailpit}/api/v1/message/${mail.ID}`);
  const { Attachments } = (await whole.json()) as { Attachments: { FileName: string }[] };
  return Attachments.map((a) => a.FileName.split('.').at(-1) ?? '').sort();
}

/** Somebody says yes to the newest paper of the kind, on the approvals page: the In-Charge, unless named. */
async function approves(browser: Browser, row: RegExp, user = 'ssae.rb'): Promise<Page> {
  const page = await as(browser, user, '/br/approvals', WIDE);
  await page
    .getByRole('row', { name: row })
    .first()
    .getByRole('button', { name: 'Approve' })
    .click();
  await expect(page.getByText('Answered.').first()).toBeVisible();
  return page;
}
test.afterAll(leave);

test('1. the admin adds an office; its roles come with it', async ({ browser }) => {
  const admin = await as(browser, 'br.admin', '/br/org');
  await expect(admin.getByRole('heading', { name: /Organogram/ })).toBeVisible();
  // an office is never deleted, so a second run finds it there
  const node = admin.getByRole('button', { name: /\(TST\)/ });
  if ((await node.count()) === 0) {
    await admin.getByRole('button', { name: 'New office' }).click();
    const form = admin.locator('.ant-drawer').last();
    await admin.waitForTimeout(600); // the drawer slides in, and a list opened meanwhile moves away
    await choose(form, 'Office level', 'SSAE/WAY');
    await form.getByLabel('Name (Bangla)').fill('পরীক্ষা');
    await form.getByLabel('Name (English)').fill('Test');
    await form.getByLabel('Code', { exact: true }).fill('TST');
    await choose(form, 'Parent office', /Rajbari/, 'Rajbari');
    await shot(admin, '1-office');
    await form.getByRole('button', { name: 'Save' }).click();
    await expect(admin.getByText('Office saved')).toBeVisible();
    await admin.goto('/br/org');
  }
  await node.dispatchEvent('click'); // the chart is wider than the window
  await expect(admin.getByText('SSAE-TST').first()).toBeVisible();
  await expect(admin.getByText('SK-TST').first()).toBeVisible();
  await shot(admin, '1-roles');
});

test('2. the admin turns the In-Charge step of stock in on; the ERC limit is 500', async ({
  browser,
}) => {
  const admin = await as(browser, 'br.admin', '/br/settings/store');
  await expect(admin.getByRole('heading', { name: 'Store settings' })).toBeVisible();
  const bar = admin
    .locator('.br-set-bar')
    .filter({ has: admin.getByRole('button', { name: 'Save override' }) });
  await choose(bar, 'SSAE/WAY', /Rajbari/, 'Rajbari');
  await choose(bar, 'Transaction', /Direct stock in/i);
  await choose(bar, 'Answer', /^On$/);
  await bar.getByLabel('Reason').fill('two people work here');
  await bar.getByRole('button', { name: 'Save override' }).click();
  await expect(admin.getByText('Saved').first()).toBeVisible();
  await choose(admin, 'SSAE/WAY', /Rajbari/, 'Rajbari'); // the issue limits, further down the page
  await expect(admin.getByRole('row', { name: /500/ }).first()).toBeVisible();
  await shot(admin, '2-limit');
});

test('3 to 5. 800 clips and 350 liners: the liners go out, the clips wait for the AEN', async ({
  browser,
}) => {
  const keeper = await as(browser, 'sk.rb', '/br/out');
  await keeper.goto('/br/dashboard');
  await expect(
    keeper.locator('strong', { hasText: /^Submit the .* monthly return$/ }),
  ).toBeVisible();
  await expect(keeper.getByRole('heading', { name: 'Out of stock and reorder' })).toBeVisible();
  await expect(keeper.getByText(/\d left of \d/).first()).toBeVisible();
  await expect(keeper.getByText('Waiting for me').first()).toBeVisible();
  await shot(keeper, '3-dashboard');
  await keeper.goto('/br/out');
  await keeper.waitForLoadState('networkidle');
  await keeper.getByRole('button', { name: 'Clear the form' }).click(); // a draft of an earlier run
  await choose(keeper, 'Gang', /74/);
  await choose(keeper, 'Person', /Karim/);
  await pickItem(keeper, ERC);
  await keeper.getByLabel('Quantity').first().fill('800');
  await keeper.getByRole('button', { name: 'Add another item' }).click();
  await pickItem(keeper, LINER);
  await keeper.getByLabel('Quantity').last().fill('350');
  await choose(keeper, 'Work type', /./);
  await keeper.getByLabel(/Description/).fill('Replace unserviceable clips, km 298/1-301/9');
  await keeper.getByRole('switch', { name: /Old material/ }).click();
  await keeper.getByLabel('Expected qty').fill('300');
  await keeper.getByLabel('From km').fill('298/1');
  await keeper.getByLabel('To km').fill('301/9');
  await expect(keeper.getByText(/500/).first()).toBeVisible(); // the limit, before anything is sent
  await shot(keeper, '4-form');
  // the liners go out now with the code of the SSAE, while the clips wait for the AEN
  let asked = Date.now() - 1000;
  await keeper.locator('button:not(li button, td button)', { hasText: 'Issue with OTP' }).click();
  await expect(keeper.getByText(/sent to the SSAE of the store/)).toBeVisible();
  await shot(keeper, '5-code');
  const code = await codeFor(keeper, 'ssae.rb', asked); // before the SSAE signs in, which sends a code too

  const incharge = await as(browser, 'ssae.rb', '/m/out', PHONE);
  await expect(incharge.getByRole('row', { name: /350/ }).first()).toBeVisible();
  await expect(incharge.getByRole('button', { name: 'Not my instruction' }).first()).toBeVisible();
  await shot(incharge, '5-phone');

  await keeper.getByLabel('Code of the SSAE').fill(code);
  await keeper.getByRole('button', { name: 'Confirm' }).click();
  await expect(keeper.getByTestId('challan-no')).toHaveText(/\.53\.003\.23\.\d+$/);
  await expect(keeper.getByText(/were separated and wait for approval/)).toBeVisible();
  await shot(keeper, '5-challan-350');
  await keeper.getByRole('button', { name: 'Done' }).click();
  await expect(
    keeper
      .getByRole('row', { name: /800/ })
      .first()
      .getByRole('button', { name: 'Issue with OTP' }),
  ).toHaveCount(0);

  const officer = await as(browser, 'aen.rb', '/br/approvals');
  await officer
    .getByRole('row', { name: /· 800 ·/ })
    .first()
    .getByText('View')
    .click();
  await shot(officer, '5-over-limit');
  await officer
    .locator('.ant-drawer')
    .getByRole('button', { name: 'Approve', exact: true })
    .click();

  await keeper.goto('/br/out');
  const row = keeper.getByRole('row', { name: /800/ }).first();
  freshCodeLimit(); // the minute between two codes
  asked = Date.now() - 1000;
  await row.getByRole('button', { name: 'Issue with OTP' }).click();
  await keeper.getByLabel('Code of the SSAE').fill(await codeFor(keeper, 'ssae.rb', asked));
  await keeper.getByRole('button', { name: 'Confirm' }).click();
  await expect(keeper.getByTestId('challan-no')).toHaveText(/\.53\.003\.23\.\d+$/);
  await shot(keeper, '5-challan-800');
  await keeper.getByRole('button', { name: 'Done' }).click();
});

test('6. old clips come back against the issue; in stock once the AEN agrees', async ({
  browser,
}) => {
  const old = () => atMain(ERC, ', pool__code="SAR", grade__code="US"');
  const before = old();
  const keeper = await as(browser, 'sk.rb', '/br/returns');
  await keeper.getByRole('tab', { name: 'Recovered' }).click();
  await choose(keeper, 'Issue (challan)', /\/300/);
  await pickItem(keeper, ERC);
  await keeper.getByRole('tabpanel').getByLabel('Quantity', { exact: true }).last().fill('285');
  await keeper.getByRole('button', { name: 'Receive', exact: true }).click();
  await expect(keeper.getByText(/^Sent for approval/).first()).toBeVisible();
  expect(old()).toBe(before); // a receipt waits for the In-Charge
  await approves(browser, /Recovered/i);
  expect(old()).toBe(before); // checked by the In-Charge; the AEN's yes takes it into stock
  await approves(browser, /Recovered/i, 'aen.rb');
  expect(old()).toBe(before + 285);
  await keeper.goto('/br/returns');
  await keeper.getByRole('tab', { name: 'Recovered' }).click();
  await keeper.getByRole('combobox', { name: 'Issue (challan)' }).click();
  await expect(keeper.getByText(/285\/300/).first()).toBeVisible();
  await shot(keeper, '6-recovered');
});

test('7. a mate asks for fish plates and bolts; Kushtia sends what Rajbari lacks', async ({
  browser,
}) => {
  const plates = atMain(PLATE);
  const mate = await as(browser, '01730000228', '/m/new', PHONE);
  await mate.getByLabel('Item name or code').fill(PLATE);
  await mate.getByRole('button', { name: `Add ${PLATE}`, exact: true }).click();
  await mate.locator('.br-m-stepper input').first().fill('20');
  await mate.getByLabel('Item name or code').fill(BOLT);
  await mate.getByRole('button', { name: `Add ${BOLT}`, exact: true }).click();
  await mate.locator('.br-m-stepper input').last().fill('80');
  await mate.getByRole('button', { name: /Items chosen: 2/ }).click();
  await mate.getByRole('group', { name: 'What is it for' }).getByRole('button').first().click();
  await mate.getByLabel('Km from').fill('299/4');
  await mate.getByRole('button', { name: 'Send request' }).click();
  await expect(mate.getByText('Request sent').first()).toBeVisible();
  const id = new URL(mate.url()).pathname.split('/').at(-1) ?? '';

  const store = await as(browser, 'ssae.rb', `/br/requisitions?id=${id}`);
  await expect(store.getByText(/8 short/)).toBeVisible();
  await shot(store, '7-short');
  const transfer = (await store
    .getByRole('link', { name: 'Ask for a transfer' })
    .getAttribute('href'))!;
  await store
    .getByLabel(/^Approve /)
    .first()
    .fill('12');
  await store.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(store.getByText(/· Approved/)).toBeVisible();
  await store.goto(transfer);
  await store.getByRole('button', { name: 'Send request' }).click();
  await expect(store.getByText('Request sent to the AEN/SAEN.')).toBeVisible();

  const officer = await as(browser, 'aen.rb', '/br/transfer');
  await officer.getByRole('button', { name: 'Find stock' }).first().click();
  // the stores that can help, not the orders in the list below
  const helper = officer
    .getByRole('row', { name: /Kushtia/ })
    .filter({ has: officer.getByRole('button', { name: 'Order', exact: true }) });
  await expect(helper).toContainText('184');
  await shot(officer, '7-where');
  await helper.getByRole('button', { name: 'Order' }).click();
  await officer.getByRole('button', { name: 'Place order' }).click();
  await expect(officer.getByText('Transfer ordered.')).toBeVisible();

  const sender = await as(browser, 'ssae.kst', '/br/transfer');
  await sender
    .getByRole('row', { name: /To dispatch/ })
    .first()
    .getByRole('link', { name: 'Open' })
    .click();
  await choose(sender, 'Carrier', /./);
  const sentAt = Date.now() - 1000;
  freshCodeLimit(); // this person has just signed in with a code
  await sender.getByRole('button', { name: /Items ready/ }).click();
  await sender.getByLabel('Code of the SSAE').fill(await codeFor(sender, 'ssae.kst', sentAt));
  await sender.getByRole('button', { name: 'Confirm' }).click();
  await expect(sender.getByText('In transit').first()).toBeVisible();
  await expect(sender.getByRole('button', { name: 'Print gate pass' })).toBeVisible();
  await shot(sender, '7-sent');

  await store.goto(new URL(sender.url()).pathname);
  await store.getByRole('button', { name: 'Received', exact: true }).click();
  await expect(store.getByText('Received.').first()).toBeVisible();
  await shot(store, '7-received');
  expect(atMain(PLATE)).toBe(plates + 8);
  await mate.goto('/m/alerts');
  await expect(mate.getByText(/reached the store/).first()).toBeVisible();
  await shot(mate, '7-mate-told');
});

test('8. a purchase requisition goes up to the DEN, waits for supply and closes', async ({
  browser,
}) => {
  const why = `Clips for the winter work ${Date.now().toString().slice(-6)}`;
  const store = await as(browser, 'ssae.rb', '/br/pr');
  await store.getByRole('button', { name: 'Ask for other items' }).click();
  const form = store.getByRole('dialog');
  await form.getByLabel('Why is it needed').fill(why);
  await pickItem(form, ERC);
  // the clips are not held in Imprest: the form says so at once
  await form.getByLabel('Quantity').fill('2000');
  await form.getByLabel('Estimated rate').fill('120');
  await form.getByRole('button', { name: 'Save draft' }).click();
  await expect(store.getByText(/cannot be held in Imprest Stock/)).toBeVisible();
  await choose(form, 'Category', 'Petty Stock');
  await form.getByRole('button', { name: 'Save draft' }).click();
  await store
    .getByRole('row', { name: new RegExp(why) })
    .getByText('Open')
    .click();
  await store.getByRole('button', { name: 'Send for approval' }).click();
  await expect(store.getByText('In approval').first()).toBeVisible();
  const link = new URL(store.url()).pathname;
  for (const user of ['aen.rb', 'den1.pey']) {
    const officer = await as(browser, user, link);
    await officer.getByRole('button', { name: 'Approve', exact: true }).click();
    await expect(officer.getByRole('button', { name: 'Approve', exact: true })).toBeHidden();
  }
  await store.goto(link);
  await expect(store.getByText('Awaiting supply').first()).toBeVisible();
  await shot(store, '8-awaiting');
  const keeper = await as(browser, 'sk.rb', '/br/in');
  await keeper.getByText('Against purchase requisition', { exact: true }).click();
  await choose(keeper, 'Purchase requisition no.', new RegExp(why));
  await expect(keeper.getByLabel('Qty')).toHaveValue('2000'); // the items come with the requisition
  await keeper.getByLabel('Procurement / contract papers').setInputFiles({
    name: 'contract.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.from('%PDF-1.4\n%%EOF\n'),
  });
  await keeper.getByRole('button', { name: 'Submit', exact: true }).click();
  await expect(keeper.getByText('Sent for approval').first()).toBeVisible();
  await approves(browser, /Against a purchase requisition/);
  await approves(browser, /Against a purchase requisition/, 'aen.rb');
  await store.goto(link);
  await expect(store.getByText('Closed').first()).toBeVisible();
  await shot(store, '8-closed');
});

test("9. Rajbari's monthly return is checked, submitted and locked", async ({ browser }) => {
  const keeper = await as(browser, 'sk.rb', '/br/monthly');
  await keeper.getByRole('row', { name: /Draft/ }).first().getByText('Open').click();
  await keeper.getByRole('button', { name: 'Mark as checked' }).click();
  // the figures are made again first, which takes a while on a busy machine
  await expect(keeper.getByText('Done.').first()).toBeVisible({ timeout: 30_000 });
  const store = await as(browser, 'ssae.rb', '/br/monthly');
  await store
    .getByRole('row', { name: /Checked/ })
    .first()
    .getByText('Open')
    .click();
  await store.getByRole('button', { name: 'Submit' }).click();
  await expect(store.getByText('Locked').first()).toBeVisible();
  await expect(store.getByText(/Mailed to/)).toBeVisible({ timeout: 60_000 }); // both files are made first
  // the AEN and SAEN, the DEN, the Chief Engineer and headquarters, each with the PDF and the Excel file
  for (const who of ['aen.rb', 'saen.rb', 'den1.pey', 'ce.west', 'adg.infra']) {
    await expect
      .poll(() => filesMailedTo(store, who), { timeout: 60_000 })
      .toEqual(['pdf', 'xlsx']);
  }
  // who checked and who sent it, by name and in the language of the page (CO-260)
  await expect(store.getByText(/^Checked by: [A-Z]/)).toBeVisible();
  await expect(store.getByText(/^Submitted by: [A-Z]/)).toBeVisible();
  await shot(store, '9-locked');
});

test('10. every level has its dashboard, and a store of another sub-division is not found', async ({
  browser,
}) => {
  // the stores of each: the DEN's nine and the office added in step 1, the railway's 49 and that one
  const SEES: Record<string, RegExp> = {
    'den1.pey': /Showing data of 10 stores/,
    'adg.infra': /Showing data of (46|50) stores/,
  };
  const seen = { 'sk.rb': 'keeper', 'ssae.rb': 'incharge', 'aen.rb': 'aen', 'ce.west': 'ce' };
  for (const [user, name] of Object.entries({ ...seen, 'den1.pey': 'den', 'adg.infra': 'hq' })) {
    const page = await as(browser, user, '/br/dashboard');
    await expect(page.locator('main h1, main h2').first()).toBeVisible();
    const stores = SEES[user];
    if (stores) await expect(page.getByText(stores).first()).toBeVisible();
    await page.waitForLoadState('networkidle');
    await page.setViewportSize({ width: 1366, height: 2000 });
    await page.waitForTimeout(800); // the charts draw themselves
    await shot(page, `10-${name}`);
  }
  // the DEN opens Jashore's return; the AEN of Rajbari asks for the same one
  const den = await as(browser, 'den1.pey', '/br/monthly');
  await den
    .getByRole('row', { name: /Jashore/ })
    .first()
    .getByText('Open')
    .click();
  const listed = await call<{ results: { id: string; office: string }[] }>(
    den,
    'get',
    '/monthly-returns/?page_size=100',
  );
  const theirs = listed.body.results.find((r) => r.office === 'SSAE/WAY-JS');
  const opened = await call(den, 'get', `/monthly-returns/${theirs?.id}/`);
  expect(opened.text).toContain('SSAE/WAY-JS');
  const aen = await as(browser, 'aen.rb', '/br/dashboard');
  expect((await call(aen, 'get', '/monthly-returns/')).status).toBe(200);
  expect((await call(aen, 'get', `/monthly-returns/${theirs?.id}/`)).status).toBe(404);
  await aen.goto('/br/monthly');
  await expect(aen.getByRole('row', { name: /Rajbari/ }).first()).toBeVisible();
  await expect(aen.getByRole('row', { name: /Jashore/ })).toHaveCount(0);
});

test('11 and 12. the rail map tells who is responsible, in both languages', async ({ browser }) => {
  const page = await as(browser, 'adg.infra', '/br/map');
  await page.waitForLoadState('networkidle');
  // the signs of the offices stand on the map once it has loaded, which takes long on a busy machine
  await expect(page.locator('.maplibregl-marker').first()).toBeAttached({ timeout: 30_000 });
  await page.waitForTimeout(2500); // the map draws itself
  const details = page.getByRole('complementary', { name: 'Details' });
  await page.getByPlaceholder(/^Search station or office/).fill('Kushtia');
  await page.getByRole('list', { name: 'Search results' }).getByRole('button').first().click();
  await expect(details).toBeVisible();
  await page.waitForTimeout(2500); // the map flies there
  // the track is drawn on a canvas: walk away from the station until a click finds it
  const box = (await page.locator('canvas.maplibregl-canvas').boundingBox())!;
  const track = details.getByText('Gauge', { exact: true });
  search: for (const far of [60, 90, 130, 180]) {
    for (let turn = 0; turn < 24; turn += 1) {
      const angle = (turn * Math.PI) / 12;
      await page.mouse.click(
        box.x + box.width / 2 + far * Math.cos(angle),
        box.y + box.height / 2 + far * Math.sin(angle),
      );
      await page.waitForTimeout(250);
      if (await track.isVisible()) break search;
    }
  }
  await expect(track).toBeVisible();
  await expect(details.getByText('Max speed')).toBeVisible();
  await expect(details.getByText('Responsible offices and people')).toBeVisible();
  await expect(details.getByRole('link', { name: /^Call/ }).first()).toBeVisible();
  await shot(page, '11-map');
  await page.getByPlaceholder(/^Search station or office/).fill('RB');
  await page
    .getByRole('list', { name: 'Search results' })
    .getByRole('button', { name: /SSAE.WAY/ })
    .first()
    .click();
  await expect(details.getByText('Stock value')).toBeVisible();
  await shot(page, '11-office');
  await speak(page, 'বাংলা');
  await page.goto('/br/dashboard');
  await expect(
    page.getByRole('navigation').getByRole('link', { name: 'হোম', exact: true }),
  ).toBeVisible();
  await page.waitForLoadState('networkidle');
  await expect(page.locator('main')).toContainText(/[০-৯]/);
  await expect(page.locator('main')).not.toContainText(/[0-9]/); // every number in Bangla digits
  await shot(page, '12-bangla');
  await page.goto('/m');
  await expect(page.getByRole('navigation', { name: 'নিচের মেনু' })).toBeVisible();
  await page.goto('/br/dashboard');
  await speak(page, 'EN');
  await expect(
    page.getByRole('navigation').getByRole('link', { name: 'Home', exact: true }),
  ).toBeVisible();
});
