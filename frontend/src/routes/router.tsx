import { createBrowserRouter, Navigate } from 'react-router';
import type { RouteObject } from 'react-router';
import { RequireAuth } from '@/auth/RequireAuth';
import { BrShell } from '@/layouts/br/BrShell';
import { ErrorPage } from './ErrorPage';
import { PAGE_ROUTES } from './pageRoutes';

/** Pages that open without signing in. */
export const PUBLIC_ROUTES: RouteObject[] = [
  { path: '/login', lazy: () => import('@/features/br-login/LoginRoute') },
  { path: '/login/first', lazy: () => import('@/features/br-login/FirstLoginRoute') },
  { path: '/login/forgot', lazy: () => import('@/features/br-login/ForgotRoute') },
  { path: '/m/start', lazy: () => import('@/features/br-mobile/StartRoute') },
  // links in e-mails of before step 12.2
  { path: '/br/set-password/:token?', element: <Navigate to="/login/first" replace /> },
];

export const routes: RouteObject[] = [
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
