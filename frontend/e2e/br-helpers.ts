import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { expect } from '@playwright/test';
import type { Browser, Locator, Page } from '@playwright/test';

// Shared by the BR specs: sign-in with the one-time code of the BR gate, on the seeded local stack only.
const MAILPIT = process.env.MAILPIT_URL ?? 'http://mailpit:8025';

/** The demo password is the one printed under "Demo users" in docs/MANUALS.md ("Password for all: `...`"); a user table with its own password column still wins. */
function passwordOf(username: string): string {
  const manuals = readFileSync(resolve(process.cwd(), '../docs/MANUALS.md'), 'utf8');
  for (const line of manuals.split('\n')) {
    const cells = line.split('|').map((c) => c.trim().replace(/`/g, ''));
    if (
      cells.length > 6 &&
      cells[2]?.split(' / ').includes(username) &&
      /^\S+$/.test(cells[3] ?? '') &&
      /\d/.test(cells[3] ?? '')
    )
      return cells[3] ?? '';
  }
  const all = /Password for all:\s*`([^`]+)`/.exec(manuals);
  if (all?.[1]) return all[1];
  throw new Error(`No demo password found in docs/MANUALS.md for ${username}`);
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
  freshCodeLimit();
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
  const wanted = page
    .locator('.ant-select-dropdown:visible .ant-select-item-option', { hasText: option })
    .first();
  await wanted.waitFor();
  if (/option-selected/.test((await wanted.getAttribute('class')) ?? '')) {
    await page.keyboard.press('Escape'); // it is the choice already
    return closed(page);
  }
  await wanted.click();
  // a list that is drawn again while it filters can lose the click
  await page.waitForTimeout(600);
  if (await wanted.isVisible()) await wanted.click();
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

/** One signed-in page per person. A person gets only three codes in ten minutes, so the session is kept for a while. */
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
    await page.getByRole('navigation').first().waitFor(); // else the silent sign-in brings the next page back here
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

/** Close the pages of `as` at the end of a spec; the sessions stay for the next one. */
export async function leave() {
  for (const page of pages.values()) await page.context().close();
  pages.clear();
}

/** The specs sign in the same few people far more often than happens in life: forget how many codes were sent. Wrong
 * codes and locks are kept. The limits themselves are tested in backend/apps/br_comms/tests. */
export function freshCodeLimit() {
  inBackend(`
from django.core.cache import cache
client = cache._cache.get_client(None, write=True)
for key in client.scan_iter("*br-otp:*"):
    client.delete(key)`);
}

/** A picture for the documents. A page behind another one is sometimes not drawn, so it comes to the front first. */
export async function shot(page: Page, name: string) {
  const file = { path: `test-results/demo-${name}.jpg`, type: 'jpeg', quality: 75 } as const;
  await page.bringToFront();
  await page.screenshot({ ...file, timeout: 5000 }).catch(() => page.screenshot(file));
}

/** Ask the server as the signed-in person: the row is about what the server allows, not about a screen. */
const tokens = new Map<Page, { at: number; authorization: string }>();
export async function call<T = Record<string, unknown>>(
  page: Page,
  method: 'get' | 'post' | 'put' | 'patch' | 'delete',
  path: string,
  data?: unknown,
): Promise<{ status: number; body: T; code: string; text: string }> {
  let known = tokens.get(page);
  if (!known || Date.now() - known.at > 240_000) {
    const [request] = await Promise.all([
      page.waitForRequest((r) => Boolean(r.headers().authorization), { timeout: 30_000 }),
      page.reload(),
    ]);
    known = { at: Date.now(), authorization: request.headers().authorization ?? '' };
    tokens.set(page, known);
  }
  const answer = await page.request.fetch(`/api/v1/br${path}`, {
    method: method.toUpperCase(),
    headers: { authorization: known.authorization, 'accept-language': 'en' },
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
  await call(page, 'get', '/notify/inbox/unread-count/'); // a fresh token
  const answer = await page.request.post(`/api/v1${path}`, {
    headers: { authorization: tokens.get(page)!.authorization },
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
