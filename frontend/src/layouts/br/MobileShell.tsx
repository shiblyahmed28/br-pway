import { Suspense } from 'react';
import { NavLink, Outlet } from 'react-router';
import { useBellCount } from '@/api/brComms';
import { useMyScope } from '@/api/brScope';
import { useInbox } from '@/api/brStock';
import { LoadingState } from '@/components/states';
import { homeOf } from '@/features/br-mobile/homeOf';
import { registerBrMobileStrings } from '@/features/br-mobile/i18n';
import { MIcon } from '@/features/br-mobile/MIcon';
import type { MIconName } from '@/features/br-mobile/MIcon';
import { useWords } from '@/features/br-mobile/words';
import { usePhoneApp } from './phoneApp';
import '@/features/br-mobile/br-mobile.css';

registerBrMobileStrings();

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
        <Suspense fallback={<LoadingState />}>
          <Outlet />
        </Suspense>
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
