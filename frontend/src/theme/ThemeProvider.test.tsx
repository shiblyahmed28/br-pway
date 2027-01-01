import { render, screen } from '@testing-library/react';
import { theme } from 'antd';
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
