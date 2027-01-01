import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { expect } from '@playwright/test';
import type { Browser, Locator, Page } from '@playwright/test';

// Shared by the BR specs: login with number, password and code, on the seeded local stack only.
const MAILPIT = process.env.MAILPIT_URL ?? 'http://mailpit:8025';

/** The code that always works on this stack: OTP_FIXED_CODE in deploy/e2e/e2e.env. */
const FIXED_CODE = '246810';

/** The demo password is the one printed under "Demo users" in docs/MANUALS.md ("Password for all: `...`"). */
export function demoPassword(): string {
  const manuals = readFileSync(resolve(process.cwd(), '../docs/MANUALS.md'), 'utf8');
  const found = /Password for all:\s*`([^`]+)`/.exec(manuals)?.[1];
  if (!found) throw new Error('No demo password found in docs/MANUALS.md');
  return found;
}

/** People log in with their mobile number; the specs name them by the short user name of the demo. */
const numbers = new Map<string, string>();
export function numberOf(username: string): string {
  if (numbers.size === 0) {
    const all = facts<Record<string, string>>(`
import json
from apps.br_org.models import Employee
print("E2E " + json.dumps(dict(Employee.objects.exclude(user=None).exclude(mobile=None).values_list("user__username", "mobile"))))`);
    for (const [name, mobile] of Object.entries(all)) numbers.set(name, mobile);
  }
  const mobile = numbers.get(username) ?? (/^\d+$/.test(username) ? username : undefined);
  if (!mobile) throw new Error(`${username} has no mobile number`);
  return mobile;
}

/** Text of the newest message with a code to the person since `after`: Mailpit, or the mock SMS outbox for a mobile number. */
async function newest(page: Page, username: string, after: number): Promise<string> {
  if (/^\d+$/.test(username)) {
    const script = `
from datetime import datetime, timezone
from apps.br_comms.models import SmsOutbox
row = SmsOutbox.objects.filter(to__endswith="${username.slice(-10)}", created_at__gte=datetime.fromtimestamp(${after / 1000}, timezone.utc)).order_by("-created_at").first()
print("E2E " + (row.text.replace("\\n", " ") if row else ""))`;
    return (
      inBackend(script)
        .split('\n')
        .find((l) => l.startsWith('E2E ')) ?? ''
    );
  }
  const list = await page.request.get(`${MAILPIT}/api/v1/messages?limit=50`);
  const { messages } = (await list.json()) as {
    messages: { ID: string; Subject: string; Created: string; To: { Address: string }[] }[];
  };
  const found = messages.find(
    (m) =>
      /(?<!\d)\d{6}(?!\d)/.test(m.Subject) && // another mail may come after it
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

/** Choose the language in the menu behind the name. */
export async function speak(page: Page, language: 'EN' | 'বাংলা') {
  await page.getByTestId('user-menu').click();
  await page.getByRole('button', { name: language, exact: true }).click();
  await page.keyboard.press('Escape');
  await page.locator('.br-person').waitFor({ state: 'hidden' });
}

/** The language belongs to the person, so it is chosen after signing in: in the menu behind the name, or on the phone's profile. */
async function inEnglish(page: Page, path: string) {
  await page.getByRole('navigation').first().waitFor();
  if (!path.startsWith('/m')) return speak(page, 'EN');
  await page.goto('/m/profile');
  await page.getByRole('button', { name: 'English', exact: true }).click();
  await page.getByRole('navigation', { name: 'Bottom menu' }).waitFor();
  await page.waitForLoadState('networkidle'); // the choice is saved
  await page.goto(path);
}

/** Turn the login page to English when it is not. */
export async function loginInEnglish(page: Page) {
  const english = page.getByRole('button', { name: 'English', exact: true });
  await english.or(page.getByRole('button', { name: 'বাংলা', exact: true })).waitFor();
  if (await english.isVisible()) await english.click();
}

/** The login page up to the step after the password. */
export async function enterPassword(page: Page, username: string, password = demoPassword()) {
  await page.locator('#mobile').fill(numberOf(username));
  await page.locator('#password').fill(password);
  await page.locator('button[type=submit]').click();
}

export async function enterCode(page: Page, code = FIXED_CODE) {
  await page.locator('.ui-otp input').click();
  await page.keyboard.type(code); // typed like a person: the sixth digit sends it
}

/** Open `path` as the demo user, in English. */
export async function signInAs(page: Page, username: string, path = '/') {
  freshCodeLimit();
  await page.goto(path);
  await enterPassword(page, username);
  await enterCode(page);
  await page.locator('.ui-otp').waitFor({ state: 'detached' });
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
  const wanted = page
    .locator('.ant-select-dropdown:visible .ant-select-item-option', { hasText: option })
    .first();
  await wanted.waitFor();
  if (/option-selected/.test((await wanted.getAttribute('class')) ?? '')) {
    await page.keyboard.press('Escape'); // it is the choice already
    return closed(page);
  }
  await wanted.click();
  // a list that is drawn again while it filters can lose the click; a chosen one is only fading out
  await page.waitForTimeout(600);
  const missed = wanted.and(page.locator(':not(.ant-select-item-option-selected)'));
  if (await missed.isVisible()) await missed.click();
  await closed(page);
}

/** Run Python in the backend of the browser-test stack (deploy/e2e/shell.py); returns what the script prints. */
export function inBackend(script: string): string {
  const url = process.env.E2E_SHELL_URL;
  if (!url) throw new Error('The browser tests run on their own stack: make e2e (scripts/e2e.sh)');
  // synchronous on purpose: the specs use it between two steps of a page
  const code = `fetch(process.argv[1], { method: 'POST', body: require('fs').readFileSync(0) }).then(async (r) => { process.stdout.write(await r.text()); process.exitCode = r.ok ? 0 : 1; })`;
  try {
    return execFileSync(process.execPath, ['-e', code, url], { input: script, encoding: 'utf8' });
  } catch (error) {
    throw new Error(`the backend script failed:\n${(error as { stdout?: string }).stdout ?? ''}`, {
      cause: error,
    });
  }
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

/** One signed-in page per person. The session is kept for a while. */
const pages = new Map<string, Page>();
const kept = (user: string) => join(tmpdir(), `br-e2e-${user}.json`);
export async function as(
  browser: Browser,
  user: string,
  path: string,
  viewport = { width: 1366, height: 900 },
): Promise<Page> {
  let page = pages.get(user);
  if (page) {
    await page.setViewportSize(viewport);
    await page.goto(path);
    await page.getByRole('navigation').first().waitFor(); // the page is there before the next step looks at it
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
    const gate = page.locator('.br-login-page');
    await gate.or(page.getByRole('navigation').first()).first().waitFor();
    inside = !(await gate.isVisible());
  }
  if (!inside) await signInAs(page, user, path);
  await page.context().storageState({ path: file });
  pages.set(user, page);
  return page;
}

/** Close the pages of `as` at the end of a spec; the sessions stay for the next one. */
export async function leave() {
  for (const page of pages.values()) await page.context().close();
  pages.clear();
}

/** The specs sign in the same few people far more often than happens in life: forget how many codes were sent. Wrong
 * codes and locks are kept. The limits themselves are tested in backend/apps/br_comms and br_login. */
export function freshCodeLimit() {
  inBackend(`
from django.core.cache import cache
client = cache._cache.get_client(None, write=True)
for pattern in ("*br-otp:*", "*br-login:*"):
    for key in client.scan_iter(pattern):
        client.delete(key)`);
}

/** A picture for the documents. A page behind another one is sometimes not drawn, so it comes to the front first. */
export async function shot(page: Page, name: string) {
  const file = { path: `test-results/demo-${name}.jpg`, type: 'jpeg', quality: 75 } as const;
  await page.bringToFront();
  await page.screenshot({ ...file, timeout: 5000 }).catch(() => page.screenshot(file));
}

/** Ask the server as the signed-in person: the row is about what the server allows, not about a screen. */
async function csrf(page: Page): Promise<string> {
  const cookies = await page.context().cookies();
  return cookies.find((c) => c.name === 'csrftoken')?.value ?? '';
}
export async function call<T = Record<string, unknown>>(
  page: Page,
  method: 'get' | 'post' | 'put' | 'patch' | 'delete',
  path: string,
  data?: unknown,
): Promise<{ status: number; body: T; code: string; text: string }> {
  const answer = await page.request.fetch(`/api/v1/br${path}`, {
    method: method.toUpperCase(),
    headers: { 'x-csrftoken': await csrf(page), 'accept-language': 'en' },
    ...(data === undefined ? {} : { data }),
  });
  const text = await answer.text();
  let body = {} as T & { error?: { code?: string; details?: { code: string }[] } };
  try {
    body = JSON.parse(text);
  } catch {
    // a file or an empty answer
  }
  return {
    status: answer.status(),
    body,
    code: body.error?.details?.[0]?.code ?? body.error?.code ?? '',
    text,
  };
}

/** The same for a file: a multipart upload to a path under `/api/v1`. */
export async function upload(
  page: Page,
  path: string,
  file: { name: string; mimeType: string; buffer: Buffer },
  fields: Record<string, string> = {},
) {
  const answer = await page.request.post(`/api/v1${path}`, {
    headers: { 'x-csrftoken': await csrf(page) },
    multipart: { ...fields, file },
  });
  return { status: answer.status(), body: (await answer.json()) as Record<string, unknown> };
}

/** Python in the backend that prints one JSON line starting with `E2E `. */
export function facts<T>(script: string): T {
  const line = inBackend(script)
    .split('\n')
    .find((l) => l.startsWith('E2E '));
  if (line === undefined) throw new Error('the backend gave no answer');
  return JSON.parse(line.slice(4)) as T;
}
