import { expect, test } from '@playwright/test';
import type { Download, Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { demoCredentials } from './demo-users';

// Sub-phase 8.4: the report list and runner, on the running stack.

async function signInAs(page: Page, username: string) {
  const { user, password } = demoCredentials(username);
  await page.goto('/');
  await page.waitForURL(/\/auth\/realms\/smart-inventory\//);
  await page.locator('#username').fill(user);
  await page.locator('#password').fill(password);
  await page.locator('#kc-login').click();
  await expect(page.getByRole('complementary')).toBeVisible();
}

const overflow = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

async function download(page: Page, button: string): Promise<{ name: string; bytes: Buffer }> {
  const wait = page.waitForEvent('download');
  await page.getByRole('button', { name: button, exact: true }).click();
  const got: Download = await wait;
  return { name: got.suggestedFilename(), bytes: readFileSync(await got.path()) };
}

async function openRunner(page: Page) {
  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await page.getByRole('link', { name: 'Stock balance' }).click();
  await expect(page.getByRole('heading', { name: 'Stock balance' })).toBeVisible();
}

test.describe.configure({ mode: 'serial' });

test('run, change the columns and export: the files hold only what was chosen', async ({
  page,
}) => {
  await signInAs(page, 'sumi');
  await openRunner(page);
  const header = page.locator('thead');
  await expect(header.getByText('Item code')).toBeVisible();
  await expect(page.getByText(/counted: WH-A, WH-B/)).toBeVisible();

  for (const name of ['Warehouse', 'Item', 'Unit', 'Reserved', 'Available'])
    await page.getByRole('checkbox', { name, exact: true }).uncheck();
  await page.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(header.getByText('Reserved')).toHaveCount(0);

  const csv = await download(page, 'CSV');
  expect(csv.name).toMatch(/^stock_balance-.*\.csv$/);
  const lines = csv.bytes
    .toString('utf-8')
    .replace(/^\uFEFF/, '')
    .split(/\r?\n/);
  expect(lines[0]).toBe('Item code,On hand');
  const xlsx = await download(page, 'XLSX');
  expect(xlsx.name).toMatch(/\.xlsx$/);
  expect(xlsx.bytes.subarray(0, 2).toString()).toBe('PK');
  const pdf = await download(page, 'PDF');
  expect(pdf.bytes.subarray(0, 4).toString()).toBe('%PDF');
});

test('a saved report comes back with its choice, and the history is kept', async ({ page }) => {
  await signInAs(page, 'sumi');
  await openRunner(page);
  const name = `E2E ${Date.now()}`;
  await page.getByText('Combined', { exact: true }).click();
  await page.getByRole('button', { name: 'Save as…' }).click();
  await page.getByRole('dialog').getByLabel('Name').fill(name);
  await page.getByRole('dialog').getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByText('Report saved.')).toBeVisible();

  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await page.getByRole('tab', { name: 'Saved' }).click();
  await page.getByRole('link', { name }).click();
  await expect(page.locator('thead').getByText('Item code')).toBeVisible();
  await expect(page.locator('.ant-segmented-item-selected')).toHaveText('Combined');

  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await page.getByRole('tab', { name: 'History' }).click();
  await expect(page.getByRole('row', { name: /Stock balance/ }).first()).toBeVisible();
  await page.getByRole('tab', { name: 'Saved' }).click();
  await page.getByRole('button', { name: `Remove ${name}` }).click();
  await expect(page.getByRole('link', { name })).toHaveCount(0);
});

test('the stock enquiry exports with its filters', async ({ page }) => {
  await signInAs(page, 'sumi');
  await page.getByRole('link', { name: 'Stock enquiry' }).click();
  await page.getByRole('button', { name: 'Export', exact: true }).click();
  const wait = page.waitForEvent('download');
  await page.getByRole('menuitem', { name: 'CSV' }).click();
  expect((await wait).suggestedFilename()).toMatch(/^stock_balance-.*\.csv$/);
});

test('the four themes, Bangla and a phone', async ({ page }) => {
  await signInAs(page, 'sumi');
  await openRunner(page);
  for (const theme of ['Light', 'Dark', 'Green', 'Classic']) {
    await page.getByRole('button', { name: theme, exact: true }).click();
    await expect(page.getByRole('button', { name: 'PDF', exact: true })).toBeVisible();
    await page.screenshot({ path: `test-results/reports-${theme}.png` });
  }
  await page.getByRole('button', { name: 'বাং' }).click();
  try {
    await expect(page.getByRole('heading', { name: 'মজুত স্থিতি' })).toBeVisible();
    await page.setViewportSize({ width: 360, height: 740 });
    await expect(page.getByRole('complementary')).not.toBeInViewport();
    expect(await overflow(page)).toBeLessThanOrEqual(0);
    await page.screenshot({ path: 'test-results/reports-360-bn.png', fullPage: false });
  } finally {
    // the language is kept for the person: the next spec expects English
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.getByRole('button', { name: 'EN', exact: true }).click();
  }
});

test('someone without reports has no menu entry and no page', async ({ page }) => {
  await signInAs(page, 'guard');
  await expect(page.getByRole('link', { name: 'Reports', exact: true })).toHaveCount(0);
  await page.goto('/reports');
  await expect(page.getByRole('heading', { name: 'Stock balance' })).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Stock balance' })).toHaveCount(0);
});
