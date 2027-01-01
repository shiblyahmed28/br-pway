import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { brAntdTheme } from './br/antdTheme';
import { BR_TEXT_PAIRS, BR_TOKENS, brCssVariables } from './br/tokens';
import { contrastRatio, MIN_CONTRAST, parseHex } from './contrast';

const SRC = join(process.cwd(), 'src');
const files = (dir: string): string[] =>
  readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path) : [path];
  });
const sources = files(SRC).filter((f) => /\.(tsx?|css|json|svg)$/.test(f) && !/\.test\./.test(f));

/** Green: a hue from yellow-green to teal, with enough colour in it to be seen as one. */
function isGreen(hex: string): boolean {
  const rgb = parseHex(hex);
  if (!rgb) return false;
  const [r, g, b] = rgb;
  const max = Math.max(...rgb);
  const spread = max - Math.min(...rgb);
  if (max !== g || spread / (max || 1) < 0.06) return false;
  const hue = 120 + (60 * (b - r)) / spread;
  return hue >= 70 && hue <= 172;
}

describe('contrast', () => {
  it('computes known ratios', () => {
    expect(contrastRatio('#000000', '#FFFFFF')).toBeCloseTo(21, 1);
    expect(contrastRatio('#FFFFFF', '#FFFFFF')).toBeCloseTo(1, 5);
    expect(contrastRatio('not-a-colour')).toBe(0);
  });

  it.each(BR_TEXT_PAIRS.map((pair) => [...pair]))('%s on %s can be read', (text, background) => {
    expect(contrastRatio(BR_TOKENS[text], BR_TOKENS[background])).toBeGreaterThanOrEqual(
      MIN_CONTRAST,
    );
  });
});

describe('no green', () => {
  it('knows green from the colours of the theme', () => {
    for (const green of ['#006A4E', '#2E7D32', '#E3F4E6', '#73D13D', '#CDEFD8', '#9BC123'])
      expect(isGreen(green), green).toBe(true);
    for (const other of ['#0F3B5C', '#E3A32B', '#B5341C', '#CBD2D8', '#FFFFFF', '#F5F8FA'])
      expect(isGreen(other), other).toBe(false);
  });

  it('there is no green colour value in frontend/src', () => {
    const found = sources.flatMap((f) =>
      [...readFileSync(f, 'utf8').matchAll(/#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b/g)]
        .filter((m) => isGreen(m[0]))
        .map((m) => `${relative(SRC, f)} ${m[0]}`),
    );
    expect(found).toEqual([]);
  });

  it('nor in a colour word or an rgb() value', () => {
    const word = /(?:color|background|fill|stroke|border)[^;,\n]*\b(?:green|lime|olive|teal)\b/i;
    const found = sources
      .filter((f) => !f.endsWith('antdTheme.ts'))
      .filter((f) => word.test(readFileSync(f, 'utf8')))
      .map((f) => relative(SRC, f));
    expect(found).toEqual([]);
  });

  it('Ant Design gets no green either, also for success', () => {
    const token = brAntdTheme().token ?? {};
    const greens = Object.entries(token).filter(([, v]) => typeof v === 'string' && isGreen(v));
    expect(greens).toEqual([]);
    expect(token.colorSuccess).toBe(BR_TOKENS.rail);
  });
});

describe('tokens', () => {
  it('matches the values of docs/mockup/README.md', () => {
    const readme = readFileSync(join(process.cwd(), '..', 'docs', 'mockup', 'README.md'), 'utf8');
    const named = readme.split('\n').flatMap((line) => {
      const [, names = '', values = ''] = line.split('|');
      const colours = [...values.matchAll(/`(#[0-9A-Fa-f]{6})`/g)].map((m) => m[1]);
      return [...names.matchAll(/`--([a-z0-9-]+)`/g)].map((m, i) => ['', m[1], colours[i]]);
    });
    expect(named.length).toBeGreaterThan(10);
    const vars = brCssVariables();
    for (const [, name, value] of named)
      expect(vars[`--${name}`]?.toUpperCase(), name).toBe(value?.toUpperCase());
  });

  it('every variable a stylesheet or component uses exists', () => {
    const text = sources.map((f) => readFileSync(f, 'utf8')).join('\n');
    const known = new Set([
      ...Object.keys(brCssVariables()),
      ...[...text.matchAll(/['"\s{;](--[a-z0-9-]+)['"]?\s*:/g)].map((m) => m[1]),
    ]);
    const used = [...text.matchAll(/var\((--[a-z0-9-]+)/g)].map((m) => m[1] as string);
    const missing = new Set(used.filter((v) => !known.has(v) && !v.startsWith('--ant-')));
    missing.delete('--print-scale'); // set by the script of the organogram while it prints
    expect([...missing]).toEqual([]);
  });
});
