import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';
import { readFileSync } from 'node:fs';

// Sub-phase 4.3: the store keeper issues stock on a phone request: within limit, code from Mailpit, challan number.
// Needs the seeded BR stack (make seed-br). The test makes its own item and stock at Cumilla through core's posting
// service inside the running backend (the ledger is append-only: the rows stay), and switches Cumilla's Store
// In-Charge approval off for direct out so that the keeper posts alone.

/** The BR demo users are listed in docs/MANUALS.md with the user name in backticks. */
function demoCredentials(username: string): { user: string; password: string } {
  const manuals = readFileSync(resolve(process.cwd(), '../docs/MANUALS.md'), 'utf8');
  for (const line of manuals.split('\n')) {
    const cells = line.split('|').map((c) => c.trim().replace(/`/g, ''));
    if (cells[2] === username && cells.length > 5)
      return { user: username, password: cells[3] ?? '' };
  }
  throw new Error(`User ${username} is not listed in docs/MANUALS.md`);
}

const MAILPIT = process.env.MAILPIT_URL ?? 'http://localhost:18025';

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

async function latestCode(page: Page, to: string, after: number): Promise<string> {
  for (let i = 0; i < 30; i += 1) {
    const list = await page.request.get(
      `${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${to}`)}&limit=5`,
    );
    const found = (await list.json()) as { messages?: { ID: string; Created: string }[] };
    const fresh = (found.messages ?? []).find((m) => new Date(m.Created).getTime() >= after);
    if (fresh) {
      const mail = await page.request.get(`${MAILPIT}/api/v1/message/${fresh.ID}`);
      const body = ((await mail.json()) as { Text: string }).Text;
      const digits = /\b(\d{6})\b/.exec(body);
      if (digits?.[1]) return digits[1];
    }
    await page.waitForTimeout(1000);
  }
  throw new Error(`no code e-mail for ${to}`);
}

async function signInAs(page: Page, username: string) {
  const { user, password } = demoCredentials(username);
  await page.goto('/');
  await page.waitForURL(/\/auth\/realms\/smart-inventory\//);
  await page.locator('#username').fill(user);
  await page.locator('#password').fill(password);
  const asked = Date.now() - 2000;
  await page.locator('#kc-login').click();
  // the sign-in code step (BR_OTP_GATE): the code comes by e-mail
  const boxes = page.locator('input[maxlength="1"]');
  const gate = await boxes
    .first()
    .waitFor({ timeout: 10000 })
    .then(() => true)
    .catch(() => false);
  if (gate) {
    const code = await latestCode(page, `${username}@pway.example`, asked);
    for (let i = 0; i < 6; i += 1) await boxes.nth(i).fill(code.charAt(i));
    await page.getByRole('button', { name: /এগিয়ে যান|Continue/ }).click();
    await boxes.first().waitFor({ state: 'detached' });
  }
  await expect(page.getByRole('navigation').first()).toBeVisible();
  await page.getByRole('button', { name: 'EN', exact: true }).click();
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
  const code = await latestCode(page, 'sk.cml@pway.example', before);
  await page.getByLabel("Issuer's code").fill(code);
  await page.screenshot({ path: 'test-results/out-4-otp.png' });
  await page.getByRole('button', { name: 'Confirm' }).click();
  await expect(page.getByTestId('challan-no')).toHaveText(/\S+/);
  await page.screenshot({ path: 'test-results/out-5-done.png' });
});
