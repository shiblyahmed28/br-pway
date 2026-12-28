import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const read = (path: string) => readFileSync(resolve(process.cwd(), '..', path), 'utf8');

// `make e2e` must never reach the demo on the same machine (docs/DECISIONS.md, D-BR-112).
describe('the browser-test stack', () => {
  const stack = read('docker-compose.e2e.yml');

  it('uses the Playwright image of the installed version', () => {
    const image = /mcr\.microsoft\.com\/playwright:v([\d.]+)-/.exec(stack)?.[1];
    const locked = /'@playwright\/test@([\d.]+)':/.exec(read('frontend/pnpm-lock.yaml'))?.[1];
    expect(image).toBeTruthy();
    expect(image).toBe(locked);
  });

  it('has its own project, no port and no settings of the normal stack', () => {
    expect(stack).toMatch(/^name: br-pway-e2e$/m);
    expect(stack).not.toMatch(/^\s+ports: (?!!reset \[\])/m);
    const base = read('docker-compose.yml');
    const services = [...base.matchAll(/^ {2}([a-z]+):\n(?:(?!^ {2}[a-z]).*\n)*? {4}ports:/gm)];
    expect(services.length).toBeGreaterThan(0);
    for (const [, name] of services)
      expect(stack).toMatch(new RegExp(`^ {2}${name}:\\n(?: {4}.*\\n)*? {4}ports: !reset`, 'm'));
    expect(stack).toContain('env_file: !override [deploy/e2e/e2e.env]');
    expect(read('scripts/e2e.sh')).toContain('--env-file deploy/e2e/e2e.env');
  });
});
