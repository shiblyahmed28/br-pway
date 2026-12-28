import { App as AntApp } from 'antd';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import { Suspense } from 'react';
import type { ReactElement } from 'react';
import { createMemoryRouter, MemoryRouter, Outlet, RouterProvider } from 'react-router';
import { PAGE_ROUTES } from '@/routes/pageRoutes';
import { ThemeProvider } from '@/theme/ThemeProvider';

export function renderApp(ui: ReactElement, route = '/') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <ThemeProvider>
      <AntApp>
        <QueryClientProvider client={client}>
          <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
        </QueryClientProvider>
      </AntApp>
    </ThemeProvider>,
  );
}

/** The app's own page table at `path`, inside `frame` (which draws an `<Outlet />`) but without sign-in. */
export function renderPages(path: string, frame: ReactElement = <Outlet />) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const router = createMemoryRouter(
    [{ element: <Suspense fallback={null}>{frame}</Suspense>, children: PAGE_ROUTES }],
    { initialEntries: [path] },
  );
  return {
    router,
    ...render(
      <ThemeProvider>
        <AntApp>
          <QueryClientProvider client={client}>
            <RouterProvider router={router} />
          </QueryClientProvider>
        </AntApp>
      </ThemeProvider>,
    ),
  };
}
