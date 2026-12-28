import { createBrowserRouter } from 'react-router';
import type { RouteObject } from 'react-router';
import { RequireAuth } from '@/auth/RequireAuth';
import { BrShell } from '@/layouts/br/BrShell';
import { ErrorPage } from './ErrorPage';
import { PAGE_ROUTES } from './pageRoutes';

/** Pages that open without signing in. */
export const PUBLIC_ROUTES: RouteObject[] = [
  { path: '/m/start', lazy: () => import('@/features/br-mobile/StartRoute') },
  { path: '/br/set-password', lazy: () => import('@/features/br-comms/SetPasswordRoute') },
  { path: '/br/set-password/:token', lazy: () => import('@/features/br-comms/SetPasswordRoute') },
];

export const routes: RouteObject[] = [
  { path: '/signin-callback', lazy: () => import('./SignInCallback'), errorElement: <ErrorPage /> },
  ...PUBLIC_ROUTES,
  {
    path: '/',
    element: (
      <RequireAuth>
        <BrShell />
      </RequireAuth>
    ),
    errorElement: <ErrorPage />,
    children: PAGE_ROUTES,
  },
];

export const createRouter = () => createBrowserRouter(routes);
