import { expect, test } from '@playwright/test';
import type { Browser, Page } from '@playwright/test';
import { signInAs } from './br-helpers';

// Phase 9 on the seeded local stack at 360x740: ask, sent back, corrected, forwarded, answered by the AEN.
// The requisition stays in the demo data (business records are never deleted).
test.use({ actionTimeout: 15_000 });
test.setTimeout(240_000);

const PHONE = { width: 360, height: 740 };
const shot = (page: Page, name: string) =>
  page.screenshot({ path: `test-results/phone-${name}.png` });

async function as(browser: Browser, user: string, path: string, viewport = PHONE): Promise<Page> {
  const page = await (await browser.newContext({ viewport })).newPage();
  await signInAs(page, user, path);
  return page;
}

/** No sideways scrolling on a 360 px phone. */
async function fits(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
}

test('a request is asked, sent back, corrected, forwarded and approved for less', async ({
  browser,
}) => {
  const asker = await as(browser, '01730000228', '/m');
  await expect(asker.getByRole('navigation', { name: 'Bottom menu' })).toBeVisible();
  await expect(asker.getByRole('navigation', { name: 'Choose what to do' })).toBeVisible();
  await fits(asker);
  await shot(asker, '1-home');
  await asker.goto('/m/new');
  await asker.getByRole('button', { name: /^Add / }).first().click();
  await shot(asker, '2-items');
  await asker.getByRole('button', { name: /Items chosen: 1/ }).click();
  await asker.getByRole('group', { name: 'What is it for' }).getByRole('button').first().click();
  await asker.getByLabel('Km from').fill('299/4');
  await fits(asker);
  await shot(asker, '3-work');
  await asker.getByRole('button', { name: 'Send request' }).click();
  await expect(asker.getByText('Request sent').first()).toBeVisible();
  await shot(asker, '4-track');
  const link = new URL(asker.url()).pathname;
  const id = link.split('/').at(-1) ?? '';

  const store = await as(browser, 'ssae.cml', `/m/approve/${id}`);
  await store.getByLabel('Comment').fill('Give the other kilometre');
  await shot(store, '5-approve');
  await store.getByRole('button', { name: 'Send back' }).click();
  await expect(store).toHaveURL(/\/m\/approvals$/);

  await asker.goto(link);
  await expect(asker.getByText('Give the other kilometre')).toBeVisible();
  await shot(asker, '6-sent-back');
  await asker.getByRole('link', { name: 'Correct and send again' }).click();
  await asker
    .getByRole('button', { name: /^More / })
    .first()
    .click();
  await shot(asker, '7-correct');
  await asker.getByRole('button', { name: /Items chosen: 1/ }).click();
  await expect(asker.getByLabel('Km from')).toHaveValue('299/4');
  await asker.getByLabel('Km to').fill('299/6');
  await asker.getByRole('button', { name: 'Send request' }).click();
  await expect(asker.getByText('Waiting for approval')).toBeVisible();

  await store.goto('/m');
  await expect(store.locator('.br-m-stats')).toBeVisible();
  await fits(store);
  await shot(store, '12-store');
  await store.goto('/m/out');
  await expect(store.getByLabel('Receiver')).toBeVisible();
  await fits(store);
  await shot(store, '13-quick-out');
  await store.setViewportSize({ width: 1366, height: 768 });
  await store.goto(`/br/requisitions?id=${id}`);
  await store.getByRole('combobox', { name: 'Forward to' }).click();
  await store.locator('.ant-select-item-option', { hasText: 'Tanvir' }).click(); // the AEN

  await store.getByRole('button', { name: 'Forward up' }).click();
  await expect(store.getByRole('button', { name: 'Forward up' })).toBeHidden();

  const officer = await as(browser, 'aen.cml', '/m');
  await expect(officer.locator('.br-m-stats')).toBeVisible();
  await fits(officer);
  await shot(officer, '8-officer');
  await officer.goto(`/m/approve/${id}`);
  await officer
    .getByRole('button', { name: /^Less / })
    .first()
    .click();
  await officer.getByRole('button', { name: 'Approve' }).click();
  await expect(officer).toHaveURL(/\/m\/approvals$/);

  await asker.goto(link);
  await expect(asker.getByText('Some items were approved for less than you asked.')).toBeVisible();
  await shot(asker, '9-approved');
});

test('the front door and the sign-in page fit a phone', async ({ browser }) => {
  const page = await (await browser.newContext({ viewport: PHONE })).newPage();
  await page.goto('/m/start');
  await fits(page);
  await shot(page, '10-start');
  await page.goto('/m');
  await page.locator('#kc-login').waitFor();
  await fits(page);
  for (const id of ['#username', '#password', '#kc-login'])
    expect((await page.locator(id).boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(47);
  await shot(page, '11-sign-in');
});
