import { render, screen } from '@testing-library/react';
import { Tag, theme } from 'antd';
import { BR_TOKENS } from './br/tokens';
import { ThemeProvider } from './ThemeProvider';

function Motion() {
  return <p>{theme.useToken().token.motion ? 'moves' : 'still'}</p>;
}

const browserAsks = (reduce: boolean) =>
  vi.spyOn(window, 'matchMedia').mockImplementation(
    (query) =>
      ({
        matches: reduce && query === '(prefers-reduced-motion: reduce)',
        media: query,
        addListener: () => {},
        removeListener: () => {},
        addEventListener: () => {},
        removeEventListener: () => {},
      }) as unknown as MediaQueryList,
  );

afterEach(() => vi.restoreAllMocks());

// BUG-235: a dialog that is still growing is easy to miss with a click.
test.each([
  [true, 'still'],
  [false, 'moves'],
])('a browser that asks for less motion (%s) gets dialogs that are %s', (reduce, expected) => {
  browserAsks(reduce);
  render(
    <ThemeProvider>
      <Motion />
    </ThemeProvider>,
  );
  expect(screen.getByText(expected)).toBeInTheDocument();
});

test('a tag of Ant Design gets our colours, not those of its own palette', () => {
  render(
    <ThemeProvider>
      <Tag color="gold">waiting</Tag>
    </ThemeProvider>,
  );
  const css = [...document.querySelectorAll('style')].map((x) => x.textContent).join('\n');
  const written = (name: string) =>
    new Set([...css.matchAll(new RegExp(`--[a-z]+-${name}:([^;}]+)`, 'g'))].map((m) => m[1]));
  // one value only: the last one written wins in the browser
  expect(written('gold-7')).toEqual(new Set([BR_TOKENS.amber]));
  expect(written('gold-1')).toEqual(new Set([BR_TOKENS.warnBg]));
  expect(written('red-7')).toEqual(new Set([BR_TOKENS.badInk]));
});
