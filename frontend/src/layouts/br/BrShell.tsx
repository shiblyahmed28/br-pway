import { useMyScope } from '@/api/brScope';
import { useInbox } from '@/api/brStock';
import { App as AntApp, ConfigProvider, Dropdown } from 'antd';
import bnBD from 'antd/locale/bn_BD';
import enGB from 'antd/locale/en_GB';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, NavLink, useLocation, useNavigate } from 'react-router';
import { endOtpSession } from '@/api/brComms';
import { useBrConfig } from '@/api/brConfig';
import { errorText } from '@/api/errors';
import { ApiError } from '@/api/errors';
import { useMe } from '@/api/me';
import { setErrorNotifier } from '@/api/queryClient';
import { useAuth } from '@/auth/AuthProvider';
import { useCan } from '@/auth/useCan';
import { BellDrawer } from './BellDrawer';
import { OtpStep } from '@/features/br-comms/OtpStep';
import { TerminologyOverlay } from '@/features/settings_registry/TerminologyOverlay';
import { setLanguage } from '@/i18n';
import { brAntdTheme } from '@/theme/br/antdTheme';
import '@/theme/br/fonts';
import { brCssVariables, brSiVariables, BR_FONT_SIZE } from '@/theme/br/tokens';
import { GlobalSearch } from '../GlobalSearch';
import { Icon } from '../icons';
import { PreferencesSync } from '../PreferencesSync';
import { BrLogo } from './BrLogo';
import { BrOutlet } from './BrOutlet';
import { isPhonePath, MobileShell } from './MobileShell';
import { registerBrShellStrings } from './i18n';
import { visibleMenu } from './menu';
import { loadTextSize, saveTextSize } from './textSize';
import '../shell.css';
import '../features.css';
import './br-shell.css';

registerBrShellStrings();

const DEFAULT_LOGO = '/br/br-logo.png';

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return (
    (parts[0]?.[0] ?? '') + (parts.length > 1 ? (parts.at(-1)?.[0] ?? '') : '')
  ).toUpperCase();
}

/** Day and date in the active language, Asia/Dhaka (stored UTC, shown Dhaka). */
export function formatShellDate(date: Date, lang: string): string {
  return new Intl.DateTimeFormat(lang === 'bn' ? 'bn-BD' : 'en-GB', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'Asia/Dhaka',
  }).format(date);
}

/** BR government shell: government strip, white header with the flag stripe, and the grouped sidebar (docs/mockup/README.md). */
export function BrShell() {
  const { t, i18n } = useTranslation('br-shell');
  const navigate = useNavigate();
  const phone = isPhonePath(useLocation().pathname);
  const { notification } = AntApp.useApp();
  const { signOut, user } = useAuth();
  const me = useMe();
  const can = useCan();
  const config = useBrConfig();
  const [navOpen, setNavOpen] = useState(false);
  const [fs, setFs] = useState(loadTextSize);
  const lang = i18n.language === 'bn' ? 'bn' : 'en';
  const antdTheme = useMemo(() => brAntdTheme(), []);
  const queryClient = useQueryClient();

  // Core pages and portals (drawers, modals) read SI's --color-* variables: point them at BR values on <body>,
  // which sits below ThemeProvider's values on <html>.
  useEffect(() => {
    const vars = brSiVariables();
    for (const [k, v] of Object.entries(vars)) document.body.style.setProperty(k, v);
    return () => {
      for (const k of Object.keys(vars)) document.body.style.removeProperty(k);
    };
  }, []);

  useEffect(() => {
    setErrorNotifier((error) =>
      error instanceof ApiError && error.code === 'otp_required'
        ? undefined // the one-time code step is on screen
        : notification.error({ message: i18n.t('errors:title'), description: errorText(error) }),
    );
  }, [notification, i18n]);

  const systemName = t('systemName');
  useEffect(() => {
    document.title = systemName;
  }, [systemName]);

  const rootStyle = { ...brCssVariables(), '--fs': `${fs}px` } as React.CSSProperties;
  const sections = visibleMenu(can);
  const scope = useMyScope();
  const person = scope.data?.person;
  const name =
    (person && (lang === 'bn' ? person.name_bn : person.name_en)) ||
    me.data?.display_name ||
    me.data?.username ||
    (user?.profile.name as string | undefined) ||
    '';
  const inbox = useInbox('');
  const waiting = Object.values(inbox.data?.counts ?? {}).reduce((a, b) => a + b, 0);
  const first = scope.data?.roles[0] ?? scope.data?.title;
  const roleName = first
    ? i18n.language === 'bn'
      ? first.name_bn || first.name_en
      : first.name_en
    : '';
  const role = me.data?.profile.designation || roleName || t('roleUnknown');
  const logo = config.data?.logo_url || DEFAULT_LOGO;

  const setSize = (n: number) => setFs(saveTextSize(n));

  // Keycloak has checked the password; the API wants the one-time code too (br.otp.login_enabled).
  if (me.error instanceof ApiError && me.error.code === 'otp_required') {
    return (
      <ConfigProvider theme={antdTheme} locale={i18n.language === 'bn' ? bnBD : enGB}>
        <div className="br-shell" style={rootStyle} data-theme="br-gov">
          <OtpStep
            // everything but the code itself: asking that again would send (and count) another code
            onVerified={() =>
              void queryClient.resetQueries({ predicate: (q) => q.queryKey[1] !== 'otp-login' })
            }
            onSignOut={() => void signOut()}
          />
        </div>
      </ConfigProvider>
    );
  }

  if (phone)
    return (
      <ConfigProvider theme={antdTheme} locale={i18n.language === 'bn' ? bnBD : enGB}>
        <div style={rootStyle} data-theme="br-gov">
          <PreferencesSync />
          <TerminologyOverlay />
          <MobileShell />
        </div>
      </ConfigProvider>
    );

  return (
    <ConfigProvider theme={antdTheme} locale={i18n.language === 'bn' ? bnBD : enGB}>
      <div
        className={`br-shell${navOpen ? ' nav-open' : ''}`}
        style={rootStyle}
        data-theme="br-gov"
      >
        <PreferencesSync />
        <TerminologyOverlay />
        <a className="br-skip" href="#content">
          {t('skipToContent')}
        </a>
        <div className="br-strip">
          <span>
            {t('govStrip')} · <time>{formatShellDate(new Date(), lang)}</time>
          </span>
          <div className="br-size" role="group" aria-label={t('textSize')}>
            <button type="button" aria-label={t('smaller')} onClick={() => setSize(fs - 1)}>
              {t('sizeDown')}
            </button>
            <button
              type="button"
              aria-label={t('normal')}
              onClick={() => setSize(BR_FONT_SIZE.default)}
            >
              {t('sizeNormal')}
            </button>
            <button type="button" aria-label={t('larger')} onClick={() => setSize(fs + 1)}>
              {t('sizeUp')}
            </button>
          </div>
        </div>
        <header className="br-header">
          <button
            type="button"
            className="br-icon-btn br-menu-btn"
            aria-label={navOpen ? t('closeMenu') : t('openMenu')}
            aria-expanded={navOpen}
            onClick={() => setNavOpen((v) => !v)}
          >
            <Icon name="menu" />
          </button>
          <BrLogo src={logo} />
          <div className="br-title">{t('systemName')}</div>
          <div className="br-search">
            <GlobalSearch />
          </div>
          <div className="br-spacer" />
          <div className="br-lang" role="group" aria-label={t('language')}>
            <button
              type="button"
              aria-pressed={lang === 'bn'}
              onClick={() => setLanguage('bn')}
              lang="bn"
            >
              {t('langBn')}
            </button>
            <button
              type="button"
              aria-pressed={lang === 'en'}
              onClick={() => setLanguage('en')}
              lang="en"
            >
              {t('langEn')}
            </button>
          </div>
          <div className="br-bell">
            <BellDrawer />
          </div>
          <Dropdown
            trigger={['click']}
            menu={{
              items: [
                { key: 'messages', label: t('myMessages'), icon: <Icon name="bell" /> },
                { key: 'signout', label: t('signOut'), icon: <Icon name="logout" /> },
              ],
              onClick: ({ key }) => {
                if (key === 'messages') navigate('/br/messages');
                if (key === 'signout') void endOtpSession().then(() => signOut());
              },
            }}
          >
            <button
              type="button"
              className="br-user"
              aria-label={t('user')}
              data-testid="user-menu"
            >
              <span className="br-avatar">{initials(name)}</span>
              <span>
                <b>{name}</b>
                <small>{role}</small>
              </span>
            </button>
          </Dropdown>
        </header>
        <div className="br-flag" aria-hidden="true" />
        <div className="br-body">
          <aside className="br-sidebar" aria-label={t('mainNavigation')}>
            <nav>
              {sections.map((s) => (
                <div key={s.group}>
                  <div className="br-nav-group">{t(`group.${s.group}`)}</div>
                  {s.entries.map((e) => (
                    <NavLink
                      key={e.key}
                      to={e.route}
                      end={e.route === '/'}
                      data-nav={e.key}
                      onClick={() => setNavOpen(false)}
                    >
                      <Icon name={e.icon} />
                      {t(e.label_key)}
                      {e.badgeSource === 'approvals.pending' && waiting > 0 && (
                        <span
                          className="br-nav-badge"
                          aria-label={t('waitingBadge', { n: waiting })}
                        >
                          {waiting}
                        </span>
                      )}
                    </NavLink>
                  ))}
                </div>
              ))}
            </nav>
          </aside>
          {navOpen && (
            <div className="br-backdrop" onClick={() => setNavOpen(false)} aria-hidden="true" />
          )}
          <main className="br-content" id="content">
            <Link to="/m" className="br-phone-link">
              {t('phoneApp')}
            </Link>
            <BrOutlet />
          </main>
        </div>
      </div>
    </ConfigProvider>
  );
}
