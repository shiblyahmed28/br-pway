import { existsSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { expect, test } from '@playwright/test';
import type { Browser, Page } from '@playwright/test';
import { choose, codeFor, pickItem, signInAs } from './br-helpers';

// Prompt 10.2: steps 1 to 12 of the demo script (docs/MANUALS.md), clicked as the people of the story.
// Run `make seed-br-reset` first: the quantities are those of the story, and the test leaves its papers behind.
// Codes come from the local Mailpit and, for the mate, from the mock SMS outbox.
test.use({ actionTimeout: 15_000 });
test.setTimeout(240_000);

const WIDE = { width: 1366, height: 900 };
const PHONE = { width: 360, height: 740 };
const ERC = 'ইলাস্টিক রেল ক্লিপ ৯০ পাঃ এ';
const LINER = 'জি এফ এন লাইনার ৯০ পাঃ এ';
const PLATE = 'ফিস প্লেট ৭৫ পাঃ এ';

/** One signed-in page per person. A person gets only three codes in ten minutes, so the session is kept for a while. */
const pages = new Map<string, Page>();
const kept = (user: string) => join(tmpdir(), `br-e2e-${user}.json`);
async function as(browser: Browser, user: string, path: string, viewport = WIDE): Promise<Page> {
  let page = pages.get(user);
  if (page) {
    await page.setViewportSize(viewport);
    await page.goto(path);
    return page;
  }
  const file = kept(user);
  const fresh = existsSync(file) && Date.now() - statSync(file).mtimeMs < 20 * 60_000;
  page = await (
    await browser.newContext({ viewport, storageState: fresh ? file : undefined })
  ).newPage();
  let inside = false;
  if (fresh) {
    await page.goto(path);
    const gate = page.locator('#username').or(page.locator('.ant-otp')).first();
    await gate.or(page.getByRole('navigation').first()).first().waitFor();
    inside = !(await gate.isVisible());
  }
  if (!inside) await signInAs(page, user, path);
  await page.context().storageState({ path: file });
  pages.set(user, page);
  return page;
}
const shot = (page: Page, name: string) =>
  page.screenshot({ path: `test-results/demo-${name}.jpg`, type: 'jpeg', quality: 75 });

test.afterAll(async () => {
  for (const page of pages.values()) await page.context().close();
});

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
    await choose(form, 'Parent office', /Cumilla/, 'Cumilla');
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

test('2. the admin turns the In-Charge step on; the ERC limit is 500', async ({ browser }) => {
  const admin = await as(browser, 'br.admin', '/br/settings/store');
  await expect(admin.getByRole('heading', { name: 'Store settings' })).toBeVisible();
  const bar = admin
    .locator('.br-set-bar')
    .filter({ has: admin.getByRole('button', { name: 'Save override' }) });
  await choose(bar, 'SSAE/WAY', /Cumilla/, 'Cumilla');
  await choose(bar, 'Transaction', /Direct stock out/i);
  await choose(bar, 'Answer', /^On$/);
  await bar.getByRole('button', { name: 'Save override' }).click();
  await expect(admin.getByText('Saved').first()).toBeVisible();
  await choose(admin, 'SSAE/WAY', /Cumilla/, 'Cumilla'); // the issue limits, further down the page
  await expect(admin.getByRole('row', { name: /500/ }).first()).toBeVisible();
  await shot(admin, '2-limit');
});

test('3 to 5. 800 clips and 350 liners: the liners go out, the clips wait for the AEN', async ({
  browser,
}) => {
  const keeper = await as(browser, 'sk.cml', '/br/out');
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
  await shot(keeper, '4-form');
  await keeper.getByRole('button', { name: 'Send for approval' }).click();
  await expect(keeper.getByText(/Waiting for the Store In-Charge/).first()).toBeVisible();
  await keeper.getByRole('button', { name: 'Done' }).click();

  const incharge = await as(browser, 'ssae.cml', '/m/approvals', PHONE);
  await shot(incharge, '5-phone');
  await incharge.setViewportSize(WIDE);
  await incharge.goto('/br/approvals');
  await incharge
    .getByRole('row', { name: /800 · 1 more/ })
    .first()
    .getByRole('button', { name: 'Approve' })
    .click();
  await expect(incharge.getByText('Answered.').first()).toBeVisible();

  const officer = await as(browser, 'aen.cml', '/br/approvals');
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
  for (const part of ['350', '800']) {
    const row = keeper.getByRole('row', { name: new RegExp(part) }).first();
    const asked = Date.now() - 1000;
    await row.getByRole('button', { name: 'Issue with OTP' }).click();
    await keeper.getByLabel("Issuer's code").fill(await codeFor(keeper, 'sk.cml', asked));
    await keeper.getByRole('button', { name: 'Confirm' }).click();
    await expect(keeper.getByTestId('challan-no')).toHaveText(/^CH\//);
    await shot(keeper, `5-challan-${part}`);
    await keeper.getByRole('button', { name: 'Done' }).click();
  }
});

test('6. old clips come back against the issue', async ({ browser }) => {
  const keeper = await as(browser, 'sk.cml', '/br/returns');
  await keeper.getByRole('tab', { name: 'Recovered' }).click();
  await choose(keeper, 'Issue (challan)', /\/300/);
  await pickItem(keeper, ERC);
  await keeper.getByRole('tabpanel').getByLabel('Quantity', { exact: true }).last().fill('285');
  await keeper.getByRole('button', { name: 'Receive', exact: true }).click();
  await expect(keeper.getByText('Received.').first()).toBeVisible();
  await shot(keeper, '6-recovered');
});

test('7. a mate asks for fish plates; Laksam sends what Cumilla lacks', async ({ browser }) => {
  const mate = await as(browser, '01730000228', '/m/new', PHONE);
  await mate.getByLabel('Item name or code').fill(PLATE);
  await mate.getByRole('button', { name: `Add ${PLATE}`, exact: true }).click();
  await mate.locator('.br-m-stepper input').first().fill('20');
  await mate.getByRole('button', { name: /Items chosen: 1/ }).click();
  await mate.getByRole('group', { name: 'What is it for' }).getByRole('button').first().click();
  await mate.getByLabel('Km from').fill('299/4');
  await mate.getByRole('button', { name: 'Send request' }).click();
  await expect(mate.getByText('Request sent').first()).toBeVisible();
  const id = new URL(mate.url()).pathname.split('/').at(-1) ?? '';

  const store = await as(browser, 'ssae.cml', `/br/requisitions?id=${id}`);
  await expect(store.getByText(/8 short/)).toBeVisible();
  await shot(store, '7-short');
  const ask = (await store.getByRole('link', { name: 'Ask for a transfer' }).getAttribute('href'))!;
  await store.getByLabel(/^Approve /).fill('12');
  await store.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(store.getByText(/· Approved/)).toBeVisible();
  await store.goto(ask);
  await store.getByRole('button', { name: 'Send request' }).click();
  await expect(store.getByText('Request sent to the AEN/SAEN.')).toBeVisible();

  const officer = await as(browser, 'aen.cml', '/br/transfer');
  await officer.getByRole('button', { name: 'Find stock' }).first().click();
  const laksam = officer.getByRole('row', { name: /Laksam/ });
  await expect(laksam).toBeVisible();
  await shot(officer, '7-where');
  await laksam.getByRole('button', { name: 'Order' }).click();
  await officer.getByRole('button', { name: 'Place order' }).click();
  await expect(officer.getByText('Transfer ordered.')).toBeVisible();

  const sender = await as(browser, 'ssae.lkm', '/br/transfer');
  await sender
    .locator('.br-out-hint', { hasText: 'To dispatch' })
    .first()
    .getByRole('link', { name: 'Open' })
    .click();
  await choose(sender, 'Carrier', /./);
  await sender.getByRole('button', { name: 'Dispatch' }).click();
  await expect(sender.getByText('In transit').first()).toBeVisible();
  await expect(sender.getByRole('button', { name: 'Print gate pass' })).toBeVisible();
  await shot(sender, '7-sent');

  await store.goto(new URL(sender.url()).pathname);
  await store.getByRole('button', { name: 'Receive', exact: true }).click();
  await expect(store.getByText('Received.').first()).toBeVisible();
  await shot(store, '7-received');
});

test('8. a purchase requisition goes up to the DEN and waits for supply', async ({ browser }) => {
  const why = `Clips for the winter work ${Date.now().toString().slice(-6)}`;
  const store = await as(browser, 'ssae.cml', '/br/pr');
  await store.getByRole('button', { name: 'New requisition' }).click();
  const form = store.getByRole('dialog');
  await form.getByLabel('Why is it needed').fill(why);
  await pickItem(form, ERC);
  await form.getByLabel('Quantity').fill('2000');
  await form.getByLabel('Estimated rate').fill('120');
  await form.getByRole('button', { name: 'Save draft' }).click();
  await store
    .getByRole('row', { name: new RegExp(why) })
    .getByText('Open')
    .click();
  await store.getByRole('button', { name: 'Send for approval' }).click();
  await expect(store.getByText('In approval').first()).toBeVisible();
  const link = new URL(store.url()).pathname;
  for (const user of ['aen.cml', 'den1.ctg']) {
    const officer = await as(browser, user, link);
    await officer.getByRole('button', { name: 'Approve', exact: true }).click();
    await expect(officer.getByRole('button', { name: 'Approve', exact: true })).toBeHidden();
  }
  await store.goto(link);
  await expect(store.getByText('Awaiting supply').first()).toBeVisible();
  await shot(store, '8-awaiting');
});

test("9. Cumilla's monthly return is checked, submitted and locked", async ({ browser }) => {
  const keeper = await as(browser, 'sk.cml', '/br/monthly');
  await keeper.getByRole('row', { name: /Draft/ }).first().getByText('Open').click();
  await keeper.getByRole('button', { name: 'Mark as checked' }).click();
  await expect(keeper.getByText('Done.').first()).toBeVisible();
  const store = await as(browser, 'ssae.cml', '/br/monthly');
  await store
    .getByRole('row', { name: /Checked/ })
    .first()
    .getByText('Open')
    .click();
  await store.getByRole('button', { name: 'Submit' }).click();
  await expect(store.getByText('Locked').first()).toBeVisible();
  await expect(store.getByText(/Mailed to/)).toBeVisible();
  await shot(store, '9-locked');
});

test('10. every level has its dashboard, and a store of another sub-division is not found', async ({
  browser,
}) => {
  const seen = { 'sk.cml': 'keeper', 'ssae.cml': 'incharge', 'aen.cml': 'aen', 'ce.east': 'ce' };
  for (const [user, name] of Object.entries({ ...seen, 'den1.ctg': 'den', 'adg.infra': 'hq' })) {
    const page = await as(browser, user, '/br/dashboard');
    await expect(page.locator('main h1, main h2').first()).toBeVisible();
    await page.waitForLoadState('networkidle');
    await page.setViewportSize({ width: 1366, height: 2000 });
    await page.waitForTimeout(800); // the charts draw themselves
    await shot(page, `10-${name}`);
  }
  // the DEN opens Feni's return; the AEN of Cumilla asks for the same one
  const den = await as(browser, 'den1.ctg', '/br/monthly');
  const opened = den.waitForRequest(/monthly-returns\/[0-9a-f-]{36}\//);
  await den.getByRole('row', { name: /Feni/ }).first().getByText('Open').click();
  const feni = (await opened).url();
  const aen = await as(browser, 'aen.cml', '/br/dashboard');
  const [own] = await Promise.all([
    aen.waitForRequest(/monthly-returns\//),
    aen.goto('/br/monthly'),
  ]);
  const { authorization = '' } = own.headers();
  expect((await aen.request.get(own.url(), { headers: { authorization } })).status()).toBe(200);
  expect((await aen.request.get(feni, { headers: { authorization } })).status()).toBe(404);
  await expect(aen.getByRole('row', { name: /Cumilla/ }).first()).toBeVisible();
  await expect(aen.getByRole('row', { name: /Feni/ })).toHaveCount(0);
});

test('11 and 12. the rail map tells who is responsible, in both languages', async ({ browser }) => {
  const page = await as(browser, 'adg.infra', '/br/map');
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(2500); // the map draws itself
  await shot(page, '11-map');
  await page.getByText('বাংলা', { exact: true }).first().click();
  await page.goto('/br/dashboard');
  await expect(page.getByText('ড্যাশবোর্ড').first()).toBeVisible();
  await page.waitForLoadState('networkidle');
  await shot(page, '12-bangla');
  await page.getByText('EN', { exact: true }).first().click();
  await expect(page.getByText('Dashboard').first()).toBeVisible();
});
