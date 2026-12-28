import { expect, test } from '@playwright/test';
import type { Browser } from '@playwright/test';
import {
  as,
  choose,
  enterCode,
  enterPassword,
  freshCodeLimit,
  facts,
  inBackend,
  leave,
  loginInEnglish,
  shot,
} from './br-helpers';

// The manual tests of docs/MANUALS.md that needed eyes on a browser: ORG-16, 19, 20 and COMMS-7, 8, 9, 15.
// Every test puts back what it changed.
test.use({ actionTimeout: 15_000 });
test.setTimeout(240_000);
test.beforeEach(freshCodeLimit);
test.afterAll(leave);

const SETUP = `
from apps.br_org import services
from core.accounts.models import User
from core.settings_registry import services as settings
org = services.br_organization()
boss = User.objects.filter(is_super_admin=True, is_active=True).first()
`;
const set = (code: string, value: string) =>
  inBackend(`${SETUP}settings.set_value(boss, "${code}", ${value}, organization=org)`);

/** Up to the step after the password, in a browser of its own. */
async function password(browser: Browser, user: string) {
  const page = await (await browser.newContext({ locale: 'en-US' })).newPage();
  await page.goto('/');
  const asked = Date.now() - 1000;
  await enterPassword(page, user);
  return { page, asked };
}

test('ORG-16: the printed organogram is the whole chart on one sheet', async ({ browser }) => {
  const admin = await as(browser, 'br.admin', '/br/org');
  await expect(admin.locator('.br-org-node').first()).toBeVisible();
  await admin.emulateMedia({ media: 'print' });
  const boxes = await admin.locator('.br-org-node').evaluateAll((all) =>
    all.map((x) => {
      const b = x.getBoundingClientRect();
      return [b.left, b.right, b.bottom] as const;
    }),
  );
  await admin.emulateMedia({ media: null });
  expect(boxes.length).toBeGreaterThanOrEqual(83);
  expect(Math.min(...boxes.map((b) => b[0]))).toBeGreaterThanOrEqual(0);
  expect(Math.max(...boxes.map((b) => b[1]))).toBeLessThanOrEqual(1512); // A3 lying down, less the margins
  expect(Math.max(...boxes.map((b) => b[2]))).toBeLessThanOrEqual(1040);
  const pdf = await admin.pdf({
    preferCSSPageSize: true,
    printBackground: true,
    path: 'test-results/organogram.pdf',
  });
  expect(pdf.toString('latin1').match(/\/Type\s*\/Page\b/g)).toHaveLength(1);
});

test('ORG-19: a store taken out of a role is gone for its holder, and comes back', async ({
  browser,
}) => {
  const admin = await as(browser, 'br.admin', '/br/users');
  const reach = () =>
    inBackend(`${SETUP}
from apps.br_org import selectors
u = User.objects.get(username="aen.rb")
print("E2E", "SSAE/WAY-KST" in {o.key for o in selectors.offices_in_scope(org, selectors.user_scope(u, org, "br.stock.view"))})`);
  await admin.getByRole('tab', { name: 'Roles' }).click();
  await choose(admin, 'Office', /Rajbari \(RB\) · AEN/, 'Rajbari');
  const tick = async () => {
    await admin
      .getByRole('row', { name: /^AEN-RB/ })
      .getByRole('button')
      .click();
    const drawer = admin.getByRole('dialog');
    await drawer.getByRole('tree').getByText('SSAE/WAY-Kushtia (KST)', { exact: true }).click();
    await drawer.getByRole('button', { name: 'Save' }).click();
    await expect(drawer).toBeHidden();
  };
  expect(reach()).toContain('E2E True');
  await tick();
  expect(reach()).toContain('E2E False');
  await tick();
  expect(reach()).toContain('E2E True');
});

test('ORG-20: an In-Charge with the right to manage staff sees only the own gangs', async ({
  browser,
}) => {
  const grant = (on: boolean) =>
    inBackend(`${SETUP}
from apps.br_org.models import BrRoleProfile
from core.rbac import services as rbac
role = BrRoleProfile.objects.get(role__code="SSAE-RB").role
codes = {p.code for p in role.permissions.all()} ${on ? '|' : '-'} {"br.hrm.manage_own"}
rbac.update_role(boss, role, {"permissions": sorted(codes)})`);
  grant(true);
  try {
    const incharge = await as(browser, 'ssae.rb', '/br/gangs');
    await expect(incharge.getByRole('cell', { name: '74', exact: true }).first()).toBeVisible();
    for (const gang of ['81', '91'])
      await expect(incharge.getByRole('cell', { name: gang, exact: true })).toHaveCount(0);
    await expect(incharge.getByText('SSAE/WAY-Kushtia (KST)')).toHaveCount(0);
    await shot(incharge, 'manual-gangs');
  } finally {
    grant(false);
  }
});

test('COMMS-7 and 8: the code goes by SMS; a remembered computer is asked for none', async ({
  browser,
}) => {
  try {
    set('br.otp.channel', '"sms"');
    const sms = await password(browser, 'saen.rb');
    await expect(sms.page.locator('.ant-otp input').first()).toBeVisible();
    await expect
      .poll(() =>
        inBackend(`
from datetime import datetime, timezone
from apps.br_comms.models import SmsOutbox
print("E2E", SmsOutbox.objects.filter(to__endswith="1713000332", created_at__gte=datetime.fromtimestamp(${sms.asked / 1000}, timezone.utc)).count())`),
      )
      .toContain('E2E 1');
    await sms.page.context().close();
    set('br.login.web_otp', '"new_browser"');
    const { page } = await password(browser, 'den1.pey');
    await page.getByRole('checkbox').check(); // remember this computer
    await enterCode(page);
    await expect(page.getByRole('navigation').first()).toBeVisible();
    await page.context().clearCookies({ name: 'br_session' });
    await page.goto('/');
    await enterPassword(page, 'den1.pey');
    await expect(page.getByRole('navigation').first()).toBeVisible();
    await page.context().close();
  } finally {
    set('br.login.web_otp', '"every_login"');
    set('br.otp.channel', '"email"');
  }
});

test('LOGIN-6: every demo person logs in with number, password and code', async ({ browser }) => {
  const people = facts<string[]>(`
import json
from apps.br_org.models import Employee
print("E2E " + json.dumps(list(Employee.objects.filter(user__is_active=True, is_active=True).values_list("user__username", flat=True))))`);
  expect(people.length).toBeGreaterThanOrEqual(11);
  for (const name of people.filter((p) => !p.startsWith('e2e'))) {
    freshCodeLimit();
    const { page } = await password(browser, name);
    await enterCode(page);
    await expect(page.locator('.br-login-page'), name).toHaveCount(0);
    await expect(page.getByRole('navigation').first(), name).toBeVisible();
    await page.context().close();
  }
});

test('LOGIN-7: five wrong passwords stop the number for 15 minutes', async ({ browser }) => {
  const page = await (await browser.newContext({ locale: 'en-US' })).newPage();
  await page.goto('/login');
  await loginInEnglish(page);
  const alert = page.getByRole('alert');
  try {
    for (let i = 0; i < 5; i += 1) {
      const answered = page.waitForResponse((r) => r.url().endsWith('/auth/login/'));
      await enterPassword(page, 'ce.west', `wrong-number-${i}`);
      await answered;
    }
    await enterPassword(page, 'ce.west');
    await expect(alert).toContainText('15');
    await shot(page, 'manual-locked');
  } finally {
    inBackend(`
from apps.br_login.models import LoginGuard
LoginGuard.objects.all().delete()`);
    await page.context().close();
  }
});

test('COMMS-15: own wording is previewed, saved and taken back', async ({ browser }) => {
  const admin = await as(browser, 'br.admin', '/br/settings/templates');
  const text = admin.locator('textarea').first();
  await expect(text).not.toBeEmpty();
  const before = await text.inputValue();
  const back = admin.getByRole('button', { name: 'Back to default' });
  await expect(back).toBeDisabled();
  await text.fill(`${before.trim()} E2E {{ office_name }}`);
  await expect(admin.getByText(/E2E SSAE\/WAY-Cumilla/)).toBeVisible();
  await expect(admin.getByText(/SMS part\(s\)/)).toBeVisible();
  await admin.getByRole('button', { name: 'Save wording' }).click();
  await expect(admin.getByText('The wording was saved.')).toBeVisible();
  await expect(back).toBeEnabled();
  await shot(admin, 'manual-wording');
  await back.click();
  const sure = admin.locator('.ant-popconfirm .ant-btn-primary');
  if (await sure.isVisible().catch(() => false)) await sure.click();
  await expect(text).toHaveValue(before);
  await expect(back).toBeDisabled();
});

test('COMMS-9: a person locked by failed stock-out codes is opened by the admin', async ({
  browser,
}) => {
  const locked = () =>
    inBackend(`
from apps.br_comms.otp import is_locked
from core.accounts.models import User
print("E2E", is_locked(User.objects.get(username="sk.kst")))`);
  // three codes in a row with five wrong tries each; the wait of a minute between two codes is skipped
  inBackend(`
from django.core.cache import cache
from apps.br_comms.models import OtpChallenge
from apps.br_comms.otp import OtpService, unlock
from core.accounts.models import User
keeper = User.objects.get(username="sk.kst")
unlock(keeper, actor=None)
client = cache._cache.get_client(None, write=True)
for _ in range(3):
    for key in client.scan_iter("*br-otp:*"):
        client.delete(key)
    sent = OtpService().send("DIRECT_OUT", user=keeper)
    for _ in range(5):
        OtpService().verify(sent.challenge_id, "not-it", user=keeper)`);
  try {
    expect(locked()).toContain('E2E True');
    const admin = await as(browser, 'br.admin', '/br/users');
    await admin
      .getByRole('row', { name: /Nasrin Akter/ })
      .getByRole('button', { name: 'Unlock code entry' })
      .click();
    await expect(admin.getByText('Code entry is open again')).toBeVisible();
    expect(locked()).toContain('E2E False');
  } finally {
    inBackend(`
from apps.br_comms.otp import unlock
from core.accounts.models import User
unlock(User.objects.get(username="sk.kst"), actor=None)`);
  }
});
