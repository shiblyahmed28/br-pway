import { createBrowserRouter } from 'react-router';
import { RequireAuth } from '@/auth/RequireAuth';
import { AppShell } from '@/layouts/AppShell';
import { ErrorPage } from './ErrorPage';

const placeholder = () => import('./PlaceholderPage');
// FUTURE(1.5+): each feature folder contributes its lazy routes here.
const PLACEHOLDER_PATHS = [
  'stock',
  'stock-out',
  'mass-out',
  'requisitions',
  'items',
  'warehouses',
  'reports',
  'admin/roles',
  'admin/settings',
];

export const routes = [
  { path: '/signin-callback', lazy: () => import('./SignInCallback'), errorElement: <ErrorPage /> },
  {
    path: '/',
    element: (
      <RequireAuth>
        <AppShell />
      </RequireAuth>
    ),
    errorElement: <ErrorPage />,
    children: [
      { index: true, lazy: () => import('./DashboardPage') },
      ...PLACEHOLDER_PATHS.map((path) => ({ path, lazy: placeholder })),
      { path: '*', lazy: () => import('./NotFoundPage') },
    ],
  },
];

export const createRouter = () => createBrowserRouter(routes);
