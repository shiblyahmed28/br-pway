import { lazy, Suspense } from 'react';
import { NavLink, useRoutes } from 'react-router';
import type { RouteObject } from 'react-router';
import { useBellCount } from '@/api/brComms';
import { useMyScope } from '@/api/brScope';
import { useInbox } from '@/api/brStock';
import { LoadingState } from '@/components/states';
import { homeOf } from '@/features/br-mobile/homeOf';
import { registerBrMobileStrings } from '@/features/br-mobile/i18n';
import { MIcon } from '@/features/br-mobile/MIcon';
import type { MIconName } from '@/features/br-mobile/MIcon';
import { useWords } from '@/features/br-mobile/words';
import { Component as NotFoundPage } from '@/routes/NotFoundPage';
import { RequirePermission } from '@/routes/RequirePermission';
import { usePhoneApp } from './phoneApp';
import '@/features/br-mobile/br-mobile.css';

registerBrMobileStrings();

const HomePage = lazy(() => import('@/features/br-mobile/HomePage'));
const NewRequestPage = lazy(() => import('@/features/br-mobile/NewRequestPage'));
const RequestsPage = lazy(() => import('@/features/br-mobile/RequestsPage'));
const TrackPage = lazy(() => import('@/features/br-mobile/TrackPage'));
const ReturnPage = lazy(() => import('@/features/br-mobile/ReturnPage'));
const StockPage = lazy(() => import('@/features/br-mobile/StockPage'));
const QuickOutPage = lazy(() => import('@/features/br-mobile/QuickOutPage'));
const ApprovalsPage = lazy(() => import('@/features/br-mobile/ApprovalsPage'));
const ApprovePage = lazy(() => import('@/features/br-mobile/ApprovePage'));
const AlertsPage = lazy(() => import('@/features/br-mobile/AlertsPage'));
const ProfilePage = lazy(() => import('@/features/br-mobile/ProfilePage'));

const PHONE_ROUTES: RouteObject[] = [
  { path: '/m', element: <HomePage /> },
  {
    element: <RequirePermission anyOf={['workflow.requisition.create']} />,
    children: [
      { path: '/m/new', element: <NewRequestPage /> },
      { path: '/m/requests', element: <RequestsPage /> },
      { path: '/m/requests/:id/edit', element: <NewRequestPage /> },
      { path: '/m/return', element: <ReturnPage /> },
      { path: '/m/stock', element: <StockPage /> },
    ],
  },
  {
    element: (
      <RequirePermission anyOf={['workflow.requisition.create', 'workflow.requisition.approve']} />
    ),
    children: [{ path: '/m/requests/:id', element: <TrackPage /> }],
  },
  {
    element: <RequirePermission anyOf={['br.store.issue']} />,
    children: [{ path: '/m/out', element: <QuickOutPage /> }],
  },
  { path: '/m/approvals', element: <ApprovalsPage /> },
  { path: '/m/approve/:id', element: <ApprovePage /> },
  { path: '/m/alerts', element: <AlertsPage /> },
  { path: '/m/profile', element: <ProfilePage /> },
  { path: '/m/*', element: <NotFoundPage /> },
];

interface Tab {
  to: string;
  icon: MIconName;
  label: string;
  n?: number;
}

export const isPhonePath = (path: string): boolean => path === '/m' || path.startsWith('/m/');

/** The phone app under `/m`: the page, and a bottom bar of four. BrShell renders it, so sign-in, the one-time code and
 *  the preferences are the same as on the desktop. */
export function MobileShell() {
  const { t, digits } = useWords();
  const page = useRoutes(PHONE_ROUTES);
  const scope = useMyScope();
  const bell = useBellCount();
  const requester = homeOf(scope.data) === 'requester';
  const inbox = useInbox('');
  const waiting = Object.values(inbox.data?.counts ?? {}).reduce((a, b) => a + b, 0);
  usePhoneApp();
  const work: Tab = requester
    ? { to: '/m/requests', icon: 'req', label: t('nav.requests') }
    : { to: '/m/approvals', icon: 'req', label: t('nav.approvals'), n: waiting };
  const tabs: Tab[] = [
    { to: '/m', icon: 'home', label: t('nav.home') },
    ...(scope.data ? [work] : []), // not before it is known who this is
    { to: '/m/alerts', icon: 'bell', label: t('nav.alerts'), n: bell.data?.unread ?? 0 },
    { to: '/m/profile', icon: 'users', label: t('nav.profile') },
  ];
  return (
    <div className="br-m">
      <main id="content">
        <Suspense fallback={<LoadingState />}>{page}</Suspense>
      </main>
      <nav className="br-m-nav" aria-label={t('nav.label')}>
        {tabs.map((x) => (
          <NavLink key={x.to} to={x.to} end={x.to === '/m'}>
            <MIcon name={x.icon} size={22} />
            {x.label}
            {(x.n ?? 0) > 0 && (
              <span className="n">{digits((x.n ?? 0) > 99 ? '99+' : (x.n ?? 0))}</span>
            )}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
