import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect } from '@playwright/test';
import type { Locator, Page } from '@playwright/test';

// Shared by the BR specs: sign-in with the one-time code of the BR gate, on the seeded local stack only.
const MAILPIT = process.env.MAILPIT_URL ?? 'http://localhost:38025';

/** The BR demo users are listed in docs/MANUALS.md with the user name in backticks. */
function passwordOf(username: string): string {
  const manuals = readFileSync(resolve(process.cwd(), '../docs/MANUALS.md'), 'utf8');
  for (const line of manuals.split('\n')) {
    const cells = line.split('|').map((c) => c.trim().replace(/`/g, ''));
    if (cells.length > 5 && cells[2]?.split(' / ').includes(username)) return cells[3] ?? '';
  }
  throw new Error(`User ${username} is not listed in docs/MANUALS.md`);
}

/** Text of the newest message to the person since `after`: Mailpit, or the mock SMS outbox for a mobile number. */
async function newest(page: Page, username: string, after: number): Promise<string> {
  if (/^\d+$/.test(username)) {
    const script = `
from datetime import datetime, timezone
from apps.br_comms.models import SmsOutbox
row = SmsOutbox.objects.filter(to__endswith="${username.slice(-10)}", created_at__gte=datetime.fromtimestamp(${after / 1000}, timezone.utc)).order_by("-created_at").first()
print("E2E " + (row.text.replace("\\n", " ") if row else ""))`;
    const out = execFileSync(
      'docker',
      ['compose', 'exec', '-T', 'backend', 'python', 'manage.py', 'shell', '-c', script],
      { cwd: resolve(process.cwd(), '..'), encoding: 'utf8' },
    );
    return out.split('\n').find((l) => l.startsWith('E2E ')) ?? '';
  }
  const list = await page.request.get(`${MAILPIT}/api/v1/messages?limit=10`);
  const { messages } = (await list.json()) as {
    messages: { ID: string; Created: string; To: { Address: string }[] }[];
  };
  const found = messages.find(
    (m) =>
      m.To.some((x) => x.Address.startsWith(`${username}@`)) &&
      new Date(m.Created).getTime() >= after,
  );
  if (!found) return '';
  const mail = await page.request.get(`${MAILPIT}/api/v1/message/${found.ID}`);
  return ((await mail.json()) as { Text: string }).Text;
}

export async function codeFor(page: Page, username: string, after: number): Promise<string> {
  for (let i = 0; i < 20; i += 1) {
    const code = /(?<!\d)(\d{6})(?!\d)/.exec(await newest(page, username, after))?.[1];
    if (code) return code;
    await page.waitForTimeout(1000);
  }
  throw new Error(`no code for ${username}`);
}

/** The language belongs to the person, so it is chosen after signing in: in the header, or on the phone's profile. */
async function inEnglish(page: Page, path: string) {
  await page.getByRole('navigation').first().waitFor();
  if (!path.startsWith('/m')) return page.getByRole('button', { name: 'EN', exact: true }).click();
  await page.goto('/m/profile');
  await page.getByRole('button', { name: 'English', exact: true }).click();
  await page.getByRole('navigation', { name: 'Bottom menu' }).waitFor();
  await page.waitForLoadState('networkidle'); // the choice is saved
  await page.goto(path);
}

/** Open `path` as the demo user, in English. */
export async function signInAs(page: Page, username: string, path = '/') {
  await page.goto(path);
  await page.locator('#username').fill(username);
  await page.locator('#password').fill(passwordOf(username));
  let asked = Date.now() - 1000;
  await page.locator('#kc-login').click();
  const boxes = page.locator('.ant-otp input');
  const again = page.getByRole('button', { name: /নতুন কোড পাঠান|Send a new code/ });
  await boxes.first().or(again).first().waitFor();
  // a code was asked for this person a moment ago (an earlier test): wait and ask again, as the page says
  for (let i = 0; i < 9 && (await boxes.count()) === 0; i += 1) {
    await page.waitForTimeout(10_000);
    if ((await boxes.count()) > 0 || !(await again.isEnabled())) continue;
    asked = Date.now() - 1000;
    await again.click();
    await page.waitForTimeout(1500);
  }
  await boxes.first().waitFor();
  const code = await codeFor(page, username, asked);
  await boxes.first().click();
  await page.keyboard.type(code); // typed like a person: the boxes hand the focus on, the last one sends it
  await boxes.first().waitFor({ state: 'detached' });
  await inEnglish(page, path);
}

/** Choose in an Ant Design select; `search` types first, for the lists the server answers. */
export async function choose(
  scope: Page | Locator,
  label: string,
  option: string | RegExp,
  search = '',
) {
  const box = scope
    .getByRole('combobox', { name: new RegExp(`^\\W*${label.replace(/[()]/g, '.')}$`) })
    .last();
  const page = 'page' in scope ? scope.page() : scope;
  await box.click();
  if (search) await box.fill(search);
  await page
    .locator('.ant-select-dropdown:visible .ant-select-item-option', { hasText: option })
    .first()
    .click();
  await closed(page);
}

/** An item by its Bangla name; the list shows the English one where there is one. */
export async function pickItem(scope: Page | Locator, name: string) {
  const page = 'page' in scope ? scope.page() : scope;
  const box = scope.getByRole('combobox', { name: 'Item', exact: true }).last();
  await box.click();
  await box.fill(name);
  await page.waitForLoadState('networkidle'); // the last answer replaces the list
  await page.waitForTimeout(700);
  await page.locator('.ant-select-dropdown:visible .ant-select-item-option').first().click();
  await closed(page);
}

/** The list of the select before fades out; its options must not be taken for those of the next one. */
export const closed = (page: Page) =>
  expect(page.locator('.ant-select-dropdown:visible')).toHaveCount(0);
