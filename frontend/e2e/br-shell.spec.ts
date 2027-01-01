import { expect, test } from '@playwright/test';
import { as, leave, speak } from './br-helpers';

// Step 15.1: the shell of the mockup and the shared parts.
test.afterAll(leave);

test('the row of words, the lists behind it, and the menu of the person', async ({ browser }) => {
  const keeper = await as(browser, 'sk.rb', '/br/stock');
  const row = keeper.getByRole('navigation', { name: 'Main navigation' });
  await expect(row.getByRole('link', { name: 'Current stock' })).toHaveAttribute(
    'aria-current',
    'page',
  );
  await expect(keeper.locator('.br-office')).toHaveText('SSAE/WAY-Rajbari');
  await expect(keeper.getByRole('button', { name: 'Master settings' })).toHaveCount(0);

  await test.step('damage is a word of its own and marks itself alone', async () => {
    await row.getByRole('link', { name: 'Damage' }).click();
    await expect(keeper).toHaveURL(/returns\?tab=damage/);
    await expect(row.locator('.on')).toHaveText('Damage');
  });
  await test.step('a page without an own word is behind More', async () => {
    await row.getByRole('button', { name: 'More' }).click();
    await keeper.getByRole('menuitem', { name: 'Memo register' }).click();
    await expect(keeper).toHaveURL(/\/br\/memo/);
    await expect(row.locator('.on')).toHaveText('More');
  });
  await test.step('text size and language', async () => {
    const size = () =>
      keeper.locator('.br-brand').evaluate((x) => parseFloat(getComputedStyle(x).fontSize));
    const before = await size();
    await keeper.getByTestId('user-menu').click();
    await keeper.getByRole('button', { name: 'Larger' }).click();
    expect(await size()).toBeGreaterThan(before);
    await keeper.getByRole('button', { name: 'Normal' }).click();
    expect(await size()).toBe(before);
    await keeper.keyboard.press('Escape');
    await speak(keeper, 'বাংলা');
    await expect(
      keeper.getByRole('navigation').getByRole('link', { name: 'হোম', exact: true }),
    ).toBeVisible();
    await expect(keeper.locator('.br-office')).toHaveText('SSAE/WAY-রাজবাড়ী');
    await speak(keeper, 'EN');
  });
});

test('on a narrow screen the row scrolls and the page does not', async ({ browser }) => {
  const keeper = await as(browser, 'sk.rb', '/br/reports', { width: 390, height: 800 });
  const row = keeper.getByRole('navigation', { name: 'Main navigation' });
  await expect(row.getByRole('link', { name: 'Reports' })).toBeInViewport(); // brought into view
  const wide = await keeper.evaluate(() => [
    document.documentElement.scrollWidth - document.documentElement.clientWidth,
    (document.querySelector('.br-nav') as HTMLElement).scrollWidth,
  ]);
  expect(wide[0]).toBeLessThanOrEqual(0);
  expect(wide[1]).toBeGreaterThan(390);
});

test('every shared part is on /dev/ui, in the bundled font, and keeps its focus visible', async ({
  browser,
}) => {
  const admin = await as(browser, 'br.admin', '/dev/ui');
  await expect(admin.getByRole('heading', { name: 'Design parts' })).toBeVisible();
  expect(
    await admin.evaluate(() => document.fonts.check("15px 'Noto Sans Bengali Variable'", 'মজুদ')),
  ).toBe(true);

  await test.step('quantity, code and date', async () => {
    const quantity = admin.getByRole('textbox', { name: 'Quantity', exact: true });
    await admin.getByRole('button', { name: 'More', exact: true }).last().click();
    await expect(quantity).toHaveValue('50');
    await admin.getByRole('textbox', { name: 'Six digit code' }).fill('471903');
    await expect(admin.getByText('Code entered: 471903')).toBeVisible();
    await admin.getByLabel('Date', { exact: true }).fill('2026-12-20');
    await expect(admin.getByLabel('Date', { exact: true })).toHaveValue('20/12/2026');
  });
  await test.step('a chart as a table', async () => {
    await admin.getByRole('button', { name: 'Show table' }).first().click();
    await expect(admin.getByRole('table', { name: 'Line chart' })).toContainText('91%');
  });
  await test.step('what has the focus can be seen', async () => {
    await admin.getByTestId('user-menu').focus();
    const unseen: string[] = [];
    for (let i = 0; i < 70; i += 1) {
      await admin.keyboard.press('Tab');
      const bad = await admin.evaluate(() => {
        const x = document.activeElement as HTMLElement | null;
        if (!x || x === document.body) return '';
        for (let at: HTMLElement | null = x, up = 0; at && up < 4; at = at.parentElement, up += 1) {
          const look = getComputedStyle(at);
          if (look.outlineStyle !== 'none' && parseFloat(look.outlineWidth) >= 2) return '';
          if (look.boxShadow !== 'none') return '';
        }
        return x.outerHTML.slice(0, 140);
      });
      if (bad) unseen.push(bad);
    }
    expect(unseen).toEqual([]);
  });
});
