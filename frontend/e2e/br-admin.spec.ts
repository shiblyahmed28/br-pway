import { randomInt } from 'node:crypto';
import { resolve } from 'node:path';
import { expect, test } from '@playwright/test';
import { as, choose, codeFor, inBackend, leave, freshCodeLimit, shot } from './br-helpers';

// The administrator's checks that needed a person in a browser (prompts 1.6, 1.7, 2.2, 3.2), on the seeded local stack.
// Each run adds one person; the clean-up batch stays a draft, so no item is made.
test.use({ actionTimeout: 15_000 });
test.setTimeout(240_000);
test.beforeAll(freshCodeLimit);
test.afterAll(leave);

test('a new user chooses a password that Keycloak accepts and signs in', async ({ browser }) => {
  const run = String(randomInt(1_000_000, 9_999_999));
  const user = `e2e${run}`;
  const admin = await as(browser, 'br.admin', '/br/users');
  await admin.getByRole('button', { name: 'New user' }).click();
  const form = admin.getByRole('dialog');
  await form.getByLabel('Name (Bangla)').fill('পরীক্ষা কিপার');
  await form.getByLabel('Name (English)').fill(`Test Keeper ${run}`);
  await choose(form, 'Designation', /./);
  await form.getByLabel('Mobile').fill(`0181${run}`);
  await form.getByLabel('E-mail').fill(`${user}@pway.example`);
  await choose(form, 'Office', /\(KST\)/, 'KST');
  await form.getByRole('combobox', { name: /Role$/ }).click(); // a multiple select stays open
  await admin
    .locator('.ant-select-dropdown:visible .ant-select-item-option', { hasText: /^SK-KST/ })
    .click();
  await admin.keyboard.press('Escape');
  await form.getByRole('button', { name: 'Save' }).click();
  await expect(admin.getByText('User created and set-password link sent')).toBeVisible();
  await admin
    .getByLabel('Search by name, mobile or ID')
    .or(admin.getByRole('searchbox'))
    .first()
    .fill(run);
  await admin.keyboard.press('Enter'); // the list is searched on Enter; the newest person may be on page 2
  await expect(admin.getByRole('row', { name: new RegExp(run) }).first()).toBeVisible();
  await shot(admin, 'admin-new-user');

  const person = await (
    await browser.newContext({ viewport: { width: 1366, height: 900 }, locale: 'en-US' })
  ).newPage();
  await person.goto('/br/set-password');
  await person.evaluate(() => localStorage.setItem('br-lang', 'en'));
  await person.reload();
  await person.getByLabel('E-mail address or mobile number').fill(`${user}@pway.example`);
  const asked = Date.now() - 1000;
  await person.getByRole('button', { name: 'Send the code' }).click();
  await person.getByLabel('Code').fill(await codeFor(person, user, asked));
  const save = async (password: string) => {
    await person.getByLabel('New password').fill(password);
    await person.getByLabel('Repeat the password').fill(password);
    await person.getByRole('button', { name: 'Save the password' }).click();
  };
  await save('short1A'); // under ten characters: the real Keycloak policy
  await expect(person.locator('.br-otp-error')).toBeVisible();
  await expect(person.getByText('Your password is set')).toBeHidden();
  await shot(person, 'admin-weak-password');
  const password = `Pway${run}Test`;
  await save(password);
  await expect(person.getByText('Your password is set')).toBeVisible();

  await person.goto('/');
  await person.locator('#username').fill(user);
  await person.locator('#password').fill(password);
  const signing = Date.now() - 1000;
  await person.locator('#kc-login').click();
  await person.locator('.ant-otp input').first().waitFor();
  const code = await codeFor(person, user, signing);
  await person.locator('.ant-otp input').first().click();
  await person.keyboard.type(code);
  await expect(person.getByRole('navigation').first()).toBeVisible();
  await shot(person, 'admin-signed-in');
  await person.context().close();

  // ORG-21: a locked login is refused by Keycloak
  const row = admin.getByRole('row', { name: new RegExp(run) }).first();
  await row.getByRole('button', { name: 'Lock login' }).click();
  await admin.locator('.ant-popconfirm .ant-btn-primary').click();
  await expect(row.getByText('Locked')).toBeVisible();
  const again = await (await browser.newContext()).newPage();
  await again.goto('/');
  await again.locator('#username').fill(user);
  await again.locator('#password').fill(password);
  await again.locator('#kc-login').click();
  await expect(again.locator('#username')).toBeVisible();
  await expect(again.locator('.ant-otp')).toHaveCount(0);
  await again.context().close();
  // a person is never deleted: the one this test made is made inactive, so that the lists show nobody of the test
  inBackend(`
from apps.br_org import services_hrm
from apps.br_org.models import Employee
for person in Employee.objects.filter(name_en="Test Keeper ${run}"):
    services_hrm.set_employee_active(person, False)`);
});

test("BR's raw item list becomes a clean-up batch that names look-alikes", async ({ browser }) => {
  const admin = await as(browser, 'br.admin', '/br/items/cleanup');
  await admin
    .locator('input[type=file]')
    .setInputFiles(resolve(process.cwd(), '../docs/data/items-526-raw.tsv'));
  await expect(admin.getByText('526', { exact: true }).first()).toBeVisible({ timeout: 60_000 });
  await admin.getByPlaceholder('Search by name').fill('কেরোসিন');
  await admin.keyboard.press('Enter');
  await expect(admin.getByText(/^Looks like: কেরোসিন/).first()).toBeInViewport();
  await shot(admin, 'admin-clean-up');
});

test('the organogram shows the railway and a DEN reads only their own part', async ({
  browser,
}) => {
  const admin = await as(browser, 'br.admin', '/br/org');
  const offices = admin.locator('.br-org-node');
  await expect(offices.first()).toBeVisible();
  const all = await offices.count();
  expect(all).toBeGreaterThanOrEqual(83);
  await expect(admin.getByText(/Proposed: 4/)).toBeVisible();
  await expect(admin.getByText(/Piloted: 1/)).toBeVisible();
  await admin.getByRole('button', { name: 'Fit to screen' }).click();
  await shot(admin, 'admin-organogram');
  await admin.locator('.ant-segmented-item', { hasText: 'West' }).click();
  await expect.poll(() => offices.count()).toBeLessThan(all);
  await admin
    .getByRole('button', { name: /\(RB\)/ })
    .last()
    .dispatchEvent('click');
  await expect(admin.getByText('SSAE-RB').first()).toBeVisible();
  await expect(admin.getByText('SK-RB').first()).toBeVisible();
  await expect(admin.getByText('Md. Rafiqul Islam').first()).toBeVisible();
  await expect(admin.getByText('Shahana Parvin').first()).toBeVisible();
  await shot(admin, 'admin-office');

  const den = await as(browser, 'den1.pey', '/br/org');
  await expect(den.locator('.br-org-node').first()).toBeVisible();
  expect(await den.locator('.br-org-node').count()).toBeLessThan(all / 2);
  await expect(den.getByRole('button', { name: 'New office' })).toHaveCount(0);
});

test('messages: matrix, wording, delivery log, SMS outbox and the bell', async ({ browser }) => {
  const admin = await as(browser, 'br.admin', '/br/settings/notifications');
  await expect(admin.getByText('Mock (demo)')).toBeVisible();
  await admin.getByRole('switch').first().click();
  await expect(admin.getByText('1 unsaved change(s)')).toBeVisible();
  await shot(admin, 'admin-matrix');
  await admin.getByRole('button', { name: 'Discard' }).click();

  await admin.goto('/br/settings/templates');
  await choose(admin, 'Channel', 'SMS');
  await expect(admin.getByText(/SMS part\(s\)/)).toBeVisible();
  await shot(admin, 'admin-wording');

  await admin.goto('/br/settings/deliveries');
  await admin.locator('.ant-table-row').first().click();
  await expect(admin.getByRole('dialog').getByText(/Recipient kind/)).toBeVisible();
  await shot(admin, 'admin-deliveries');

  // COMMS-2: a message through the mock provider (a new database has none)
  inBackend(
    "from apps.br_comms.services import send_sms; send_sms('01730000228', 'আপনার কোড ১২৩৪৫৬')",
  );
  await admin.goto('/br/dev/sms-outbox');
  await expect(admin.getByRole('row', { name: /8801730000228/ }).first()).toBeVisible();
  await shot(admin, 'admin-sms-outbox');

  const officer = await as(browser, 'aen.rb', '/');
  await officer.getByRole('button', { name: 'Notifications' }).click();
  await expect(officer.locator('.notification').first()).toBeVisible();
  await officer.waitForTimeout(600); // the drawer slides in
  await shot(officer, 'admin-bell');

  // COMMS-17: a click marks one message read and opens its page; then all of them
  const unread = async () => {
    const answer = await officer.waitForResponse((r) => r.url().includes('/inbox/unread-count/'));
    return ((await answer.json()) as { unread: number }).unread;
  };
  let counted = unread();
  await officer.reload();
  const before = await counted;
  expect(before).toBeGreaterThan(1);
  await officer.getByRole('button', { name: 'Notifications' }).click();
  counted = unread();
  await officer.locator('.notification.unread').first().click();
  expect(await counted).toBe(before - 1);
  await expect(officer.getByRole('dialog', { name: 'Notifications' })).toBeHidden();
  await expect(officer).not.toHaveURL(/\/dashboard|localhost\/$/); // the page of the message
  await officer.goto('/'); // its document may lie open over the bell
  await officer.getByRole('button', { name: 'Notifications' }).click();
  counted = unread();
  await officer.getByRole('button', { name: 'Mark all read' }).click();
  expect(await counted).toBe(0);
  await expect(officer.locator('.notification.unread')).toHaveCount(0);
});
