import { createBrowserRouter } from 'react-router';
import { RequireAuth } from '@/auth/RequireAuth';
import { AppShell } from '@/layouts/AppShell';
import { ErrorPage } from './ErrorPage';

const placeholder = () => import('./PlaceholderPage');
// Feature folders contribute their lazy routes below; the rest are placeholders until their phase.
const PLACEHOLDER_PATHS = [
  'stock',
  'stock-out',
  'mass-out',
  'requisitions',
  'items',
  'warehouses',
  'reports',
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
      {
        path: 'admin/organization',
        lazy: () => import('@/features/organizations/OrganizationPage'),
      },
      { path: 'admin/org-units', lazy: () => import('@/features/organizations/OrgUnitsPage') },
      { path: 'admin/users', lazy: () => import('@/features/accounts/UsersPage') },
      { path: 'admin/users/:id', lazy: () => import('@/features/accounts/UserDetailPage') },
      { path: 'admin/employees', lazy: () => import('@/features/accounts/EmployeesPage') },
      { path: 'admin/roles', lazy: () => import('@/features/rbac/RolesPage') },
      { path: 'profile', lazy: () => import('@/features/accounts/ProfilePage') },
      { path: 'preferences', lazy: () => import('@/features/accounts/PreferencesPage') },
      ...PLACEHOLDER_PATHS.map((path) => ({ path, lazy: placeholder })),
      { path: '*', lazy: () => import('./NotFoundPage') },
    ],
  },
];

export const createRouter = () => createBrowserRouter(routes);
