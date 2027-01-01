import { Suspense, useEffect, useState } from 'react';
import { App as AntApp, ConfigProvider } from 'antd';
import { useTranslation } from 'react-i18next';
import { Link, Outlet, useLocation } from 'react-router';
import { useBrConfig } from '@/api/brConfig';
import { useMyScope } from '@/api/brScope';
import { useInbox } from '@/api/brStock';
import { errorText } from '@/api/errors';
import { useMe } from '@/api/me';
import { setErrorNotifier } from '@/api/queryClient';
import { useCan } from '@/auth/useCan';
import { LoadingState } from '@/components/states';
import { TerminologyOverlay } from '@/features/settings_registry/TerminologyOverlay';
import { PreferencesSync } from '../PreferencesSync';
import { BellDrawer } from './BellDrawer';
import { BrLogo } from './BrLogo';
import { MenuRow } from './MenuRow';
import { isPhonePath, MobileShell } from './MobileShell';
import { PersonMenu } from './PersonMenu';
import { registerBrShellStrings } from './i18n';
import { visibleMenu } from './menu';
import { loadTextSize, saveTextSize } from './textSize';
import '../shell.css';
import '../features.css';
import './br-shell.css';

registerBrShellStrings();

const DEFAULT_LOGO = '/br/br-logo.png';

/** The frame of every page (docs/mockup/theme.html, `shell`): blue bar with emblem, system name and office, messages
 *  and person; the yellow stripe; one row of menu words. */
export function BrShell() {
  const { t, i18n } = useTranslation('br-shell');
  const phone = isPhonePath(useLocation().pathname);
  const { notification } = AntApp.useApp();
  const me = useMe();
  const can = useCan();
  const config = useBrConfig();
  const [fs, setFs] = useState(loadTextSize);
  const bn = i18n.language === 'bn';

  useEffect(() => {
    setErrorNotifier((error) =>
      notification.error({ message: i18n.t('errors:title'), description: errorText(error) }),
    );
  }, [notification, i18n]);

  const systemName = t('systemName');
  useEffect(() => {
    document.title = systemName;
  }, [systemName]);

  const scope = useMyScope();
  const inbox = useInbox('');
  const waiting = Object.values(inbox.data?.counts ?? {}).reduce((a, b) => a + b, 0);
  const sections = visibleMenu(can);
  const named = (x?: { name_bn: string; name_en: string } | null) =>
    (bn ? x?.name_bn || x?.name_en : x?.name_en) ?? '';
  const name = named(scope.data?.person) || me.data?.display_name || me.data?.username || '';
  const role =
    me.data?.profile.designation ||
    named(scope.data?.roles[0] ?? scope.data?.title) ||
    t('roleUnknown');

  const post = scope.data?.roles[0];
  // a person of no office (the administrator) works for the whole railway
  const office = (bn ? post?.office_name_bn : post?.office_name_en) || t('railway');

  const rootStyle = { '--fs': `${fs}px` } as React.CSSProperties;
  // tables, fields and dialogs of Ant Design grow with the rest
  const sized = { cssVar: { key: `br-${fs}` }, token: { fontSize: fs } };
  if (phone)
    return (
      <ConfigProvider theme={sized}>
        <div style={rootStyle}>
          <PreferencesSync />
          <TerminologyOverlay />
          <MobileShell />
        </div>
      </ConfigProvider>
    );

  return (
    <ConfigProvider theme={sized}>
      <div className="br-shell" style={rootStyle}>
        <PreferencesSync />
        <TerminologyOverlay />
        <a className="br-skip" href="#content">
          {t('skipToContent')}
        </a>
        <header className="br-top">
          <Link to="/br/dashboard" aria-label={t('menu.dashboard')}>
            <BrLogo src={config.data?.logo_url || DEFAULT_LOGO} />
          </Link>
          <div>
            <div className="br-brand">{systemName}</div>
            <div className="br-office">{office}</div>
          </div>
          <div className="br-top-side">
            <BellDrawer />
            <PersonMenu
              name={name}
              role={role}
              entries={sections.find((s) => s.group === 'person')?.entries ?? []}
              size={fs}
              onSize={(n) => setFs(saveTextSize(n))}
            />
          </div>
        </header>
        <MenuRow sections={sections} waiting={waiting} />
        <main className="br-content" id="content">
          <Link to="/m" className="br-phone-link">
            {t('phoneApp')}
          </Link>
          <Suspense fallback={<LoadingState />}>
            <Outlet />
          </Suspense>
        </main>
      </div>
    </ConfigProvider>
  );
}
