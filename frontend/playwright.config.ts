import { defineConfig } from '@playwright/test';

// `make e2e` runs this in the official Playwright image, on a stack of its own (docker-compose.e2e.yml).
// The spec files share one demo story and run in the order of their names, one after the other.
export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  reporter: [['list']],
  outputDir: 'test-results',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost',
    // empty: the browser that belongs to this version of Playwright
    channel: process.env.E2E_CHANNEL || undefined,
    // a click must not meet a dialog that is still growing (BUG-235)
    contextOptions: { reducedMotion: 'reduce' },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
});
