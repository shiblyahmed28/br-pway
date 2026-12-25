import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { expect, test } from '@playwright/test';
import { codeFor, signInAs } from './br-helpers';

// Sub-phase 4.3: the store keeper issues stock on a phone request: within limit, code from Mailpit, challan number.
// Needs the seeded BR stack (make seed-br). The test makes its own item and stock at Cumilla through core's posting
// service inside the running backend (the ledger is append-only: the rows stay), and switches Cumilla's Store
// In-Charge approval off for direct out so that the keeper posts alone.

const SETUP = `
import json
from apps.br_items.tests.world import build_store
from apps.br_org import services as org_services
from apps.br_store import services
org = org_services.br_organization()
store = build_store(org, name="E2E clip")
store.receive(500)
services.save_override(store.actor, org, store.office, "direct_out", incharge=False, inspection=None)
print("E2E-JSON " + json.dumps({"code": store.item.code, "name": store.item.name_en}))
`;

function setupStock(): { code: string; name: string } {
  const out = execFileSync(
    'docker',
    ['compose', 'exec', '-T', 'backend', 'python', 'manage.py', 'shell', '-c', SETUP],
    { cwd: resolve(process.cwd(), '..'), encoding: 'utf8' },
  );
  const line = out.split('\n').find((l) => l.startsWith('E2E-JSON '));
  if (!line) throw new Error(`setup printed nothing useful: ${out}`);
  return JSON.parse(line.slice('E2E-JSON '.length));
}

test.use({ actionTimeout: 10_000, viewport: { width: 1366, height: 768 } });

test('SK-CML issues within the limit with a code and gets a challan number', async ({ page }) => {
  const stock = setupStock();
  await signInAs(page, 'sk.cml');
  await page.goto('/br/out');
  await expect(page.getByRole('heading', { name: 'Direct stock out (issue items)' })).toBeVisible();

  await page.getByRole('combobox', { name: 'Gang' }).click();
  await page.locator('.ant-select-item-option').first().click();
  await page.getByRole('combobox', { name: 'Person' }).click();
  await page.locator('.ant-select-item-option').first().click();
  await page.screenshot({ path: 'test-results/out-1-receiver.png' });

  await page.getByRole('combobox', { name: 'Item' }).fill(stock.code);
  await page.locator('.ant-select-item-option', { hasText: stock.code }).click();
  await page.getByLabel('Quantity').fill('25');
  await page.screenshot({ path: 'test-results/out-2-items.png' });

  await page.getByRole('combobox', { name: 'Work type' }).click();
  await page.locator('.ant-select-item-option').first().click();
  await page.getByLabel(/Description/).fill('Routine maintenance on the up line');
  await page.screenshot({ path: 'test-results/out-3-work.png' });

  const before = Date.now() - 2000;
  await page.getByRole('button', { name: 'Issue with OTP' }).click();
  const code = await codeFor(page, 'sk.cml', before);
  await page.getByLabel("Issuer's code").fill(code);
  await page.screenshot({ path: 'test-results/out-4-otp.png' });
  await page.getByRole('button', { name: 'Confirm' }).click();
  await expect(page.getByTestId('challan-no')).toHaveText(/\S+/);
  await page.screenshot({ path: 'test-results/out-5-done.png' });
});
