import { lazy, Suspense } from 'react';
import { matchRoutes, Navigate, Outlet, useLocation, useRoutes } from 'react-router';
import type { RouteObject } from 'react-router';
import { useMyScope } from '@/api/brScope';
import { errorText } from '@/api/errors';
import { homeOf } from '@/features/br-mobile/homeOf';
import { ErrorState, LoadingState } from '@/components/states';
import { RequirePermission } from '@/routes/RequirePermission';

const DashboardPage = lazy(() => import('@/features/br-dash/DashboardPage'));
const RailMapPage = lazy(() => import('@/features/br-map/RailMapPage'));
const MonthlyReturnPage = lazy(() => import('@/features/br-reports/MonthlyReturnPage'));
const ReportsPage = lazy(() => import('@/features/br-reports/ReportsPage'));
const OrganogramPage = lazy(() => import('@/features/br-org/OrganogramPage'));
const UsersPage = lazy(() => import('@/features/br-org/UsersPage'));
const GangsPage = lazy(() => import('@/features/br-org/GangsPage'));
const ItemMasterPage = lazy(() => import('@/features/br-items/ItemMasterPage'));
const CleanupPage = lazy(() => import('@/features/br-items/CleanupPage'));
const OpeningStockPage = lazy(() => import('@/features/br-store/OpeningStockPage'));
const DirectOutPage = lazy(() => import('@/features/br-store/DirectOutPage'));
const StockInPage = lazy(() => import('@/features/br-store/StockInPage'));
const ReceiptsPage = lazy(() => import('@/features/br-store/ReceiptsPage'));
const RequisitionsPage = lazy(() => import('@/features/br-store/RequisitionsPage'));
const CurrentStockPage = lazy(() => import('@/features/br-store/CurrentStockPage'));
const ApprovalsPage = lazy(() => import('@/features/br-store/ApprovalsPage'));
const AuditPage = lazy(() => import('@/features/br-store/AuditPage'));
const ReturnsPage = lazy(() => import('@/features/br-store/ReturnsPage'));
const TransferPage = lazy(() => import('@/features/br-transfer/TransferPage'));
const TransferDetailPage = lazy(() => import('@/features/br-transfer/TransferDetailPage'));
const PurchaseRequisitionPage = lazy(
  () => import('@/features/br-purchase/PurchaseRequisitionPage'),
);
const PrDetailPage = lazy(() => import('@/features/br-purchase/PrDetailPage'));
const StoreSettingsPage = lazy(() => import('@/features/br-store/StoreSettingsPage'));
const OtpPreferencePage = lazy(() => import('@/features/br-comms/OtpPreferencePage'));
const HelpPage = lazy(() => import('@/features/br-help/HelpPage'));
const NotificationMatrixPage = lazy(() => import('@/features/br-comms/NotificationMatrixPage'));
const TemplatesPage = lazy(() => import('@/features/br-comms/TemplatesPage'));
const DeliveriesPage = lazy(() => import('@/features/br-comms/DeliveriesPage'));
const MyMessagesPage = lazy(() => import('@/features/br-comms/MyMessagesPage'));
const SmsOutboxPage = lazy(() => import('@/features/br-comms/SmsOutboxPage'));
const DevGate = lazy(() =>
  import('@/features/br-comms/SmsOutboxPage').then((m) => ({ default: m.DevGate })),
);

/** The dashboard is the home page; a requester has none and works in the phone app. */
function HomeRedirect() {
  const scope = useMyScope();
  if (scope.isLoading) return <LoadingState />;
  if (!scope.data)
    return <ErrorState title={errorText(scope.error)} onRetry={() => void scope.refetch()} />;
  const requester = homeOf(scope.data) === 'requester';
  return <Navigate to={requester ? '/m' : '/br/dashboard'} replace />;
}

/**
 * BR pages. Core's router has no edition route hook (TODO: UPSTREAM request), so BrShell, which is BR's own slot,
 * serves these paths itself and leaves every other path to core's router through `<Outlet />`.
 */
export const BR_ROUTES: RouteObject[] = [
  { path: '/br/dashboard', element: <DashboardPage /> },
  {
    element: <RequirePermission anyOf={['br.map.view']} />,
    children: [{ path: '/br/map', element: <RailMapPage /> }],
  },
  { path: '/', element: <HomeRedirect /> },
  {
    element: <RequirePermission anyOf={['br.org.view']} />,
    children: [{ path: '/br/org', element: <OrganogramPage /> }],
  },
  {
    element: <RequirePermission anyOf={['br.hrm.manage']} />,
    children: [{ path: '/br/users', element: <UsersPage /> }],
  },
  {
    element: <RequirePermission anyOf={['br.hrm.manage', 'br.hrm.manage_own']} />,
    children: [{ path: '/br/gangs', element: <GangsPage /> }],
  },
  {
    element: <RequirePermission anyOf={['br.items.manage', 'br.items.view']} />,
    children: [{ path: '/br/items', element: <ItemMasterPage /> }],
  },
  {
    element: <RequirePermission anyOf={['br.items.manage']} />,
    children: [{ path: '/br/items/cleanup', element: <CleanupPage /> }],
  },
  {
    element: <RequirePermission anyOf={['br.settings.manage']} />,
    children: [{ path: '/br/settings/store', element: <StoreSettingsPage /> }],
  },
  {
    element: <RequirePermission anyOf={['br.opening.enter', 'br.opening.approve']} />,
    children: [{ path: '/br/opening', element: <OpeningStockPage /> }],
  },
  {
    element: <RequirePermission anyOf={['br.store.issue']} />,
    children: [{ path: '/br/out', element: <DirectOutPage /> }],
  },
  {
    element: <RequirePermission anyOf={['br.store.receive']} />,
    children: [
      { path: '/br/in', element: <StockInPage /> },
      { path: '/br/in/list', element: <ReceiptsPage /> },
      { path: '/br/returns', element: <ReturnsPage /> },
    ],
  },
  {
    element: <RequirePermission anyOf={['workflow.requisition.create']} />,
    children: [{ path: '/br/requisitions', element: <RequisitionsPage /> }],
  },
  {
    element: <RequirePermission anyOf={['br.audit.run']} />,
    children: [{ path: '/br/audit', element: <AuditPage /> }],
  },
  {
    element: (
      <RequirePermission
        anyOf={[
          'br.transfer.view',
          'br.transfer.request',
          'br.transfer.order',
          'br.transfer.dispatch',
          'br.transfer.receive',
          'br.transfer.inspect',
        ]}
      />
    ),
    children: [
      { path: '/br/transfer', element: <TransferPage /> },
      { path: '/br/transfer/:id', element: <TransferDetailPage /> },
    ],
  },
  {
    element: <RequirePermission anyOf={['br.pr.view']} />,
    children: [
      { path: '/br/pr', element: <PurchaseRequisitionPage /> },
      { path: '/br/pr/:id', element: <PrDetailPage /> },
    ],
  },
  {
    element: <RequirePermission anyOf={['br.reports.view']} />,
    children: [
      { path: '/br/monthly', element: <MonthlyReturnPage /> },
      { path: '/br/reports', element: <ReportsPage /> },
    ],
  },
  { path: '/br/approvals', element: <ApprovalsPage /> },
  {
    element: <RequirePermission anyOf={['br.stock.view']} />,
    children: [{ path: '/br/stock', element: <CurrentStockPage /> }],
  },
  { path: '/br/otp-preference', element: <OtpPreferencePage /> },
  { path: '/br/help', element: <HelpPage /> },
  {
    element: <RequirePermission anyOf={['br.notify.manage']} />,
    children: [
      { path: '/br/settings/notifications', element: <NotificationMatrixPage /> },
      { path: '/br/settings/templates', element: <TemplatesPage /> },
    ],
  },
  {
    element: <RequirePermission anyOf={['br.notify.log']} />,
    children: [{ path: '/br/settings/deliveries', element: <DeliveriesPage /> }],
  },
  { path: '/br/messages', element: <MyMessagesPage /> },
  {
    // The mock SMS outbox: while the demo bar is on, or with `br.notify.log`.
    element: <DevGate />,
    children: [{ path: '/br/dev/sms-outbox', element: <SmsOutboxPage /> }],
  },
];

function BrPages() {
  return <Suspense fallback={<LoadingState />}>{useRoutes(BR_ROUTES)}</Suspense>;
}

/** The content area of BrShell: a BR page when the path is one, otherwise whatever core's router matched. */
export function BrOutlet() {
  const location = useLocation();
  return matchRoutes(BR_ROUTES, location) ? <BrPages /> : <Outlet />;
}
