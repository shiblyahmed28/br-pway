import { App as AntApp, Dropdown } from 'antd';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { NavLink, Outlet, useNavigate } from 'react-router';
import { errorText } from '@/api/errors';
import { useMe } from '@/api/me';
import { setErrorNotifier } from '@/api/queryClient';
import { useAuth } from '@/auth/AuthProvider';
import { useCan } from '@/auth/useCan';
import { localizeDigits } from '@/i18n/digits';
import { Icon } from './icons';
import { LanguageToggle } from './LanguageToggle';
import { NAV } from './nav';
import { OrgSwitcher } from './OrgSwitcher';
import { PreferencesSync } from './PreferencesSync';
import { ThemeSwitcher } from './ThemeSwitcher';
import './shell.css';
import './features.css';

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return (
    (parts[0]?.[0] ?? '') + (parts.length > 1 ? (parts.at(-1)?.[0] ?? '') : '')
  ).toUpperCase();
}

/** Sidebar + header + content, same structure as docs/mockup/theme.html. */
export function AppShell() {
  const { t, i18n } = useTranslation();
  const { notification } = AntApp.useApp();
  const { signOut, user } = useAuth();
  const me = useMe();
  const can = useCan();
  const navigate = useNavigate();
  const [navOpen, setNavOpen] = useState(false);

  useEffect(() => {
    setErrorNotifier((error) =>
      notification.error({ message: t('errors:title'), description: errorText(error) }),
    );
  }, [notification, t]);

  const name =
    me.data?.display_name || me.data?.username || (user?.profile.name as string | undefined) || '';
  const notificationCount = 0; // FUTURE(2.3): unread count from the notification engine

  return (
    <div className={`shell${navOpen ? ' nav-open' : ''}`}>
      <PreferencesSync />
      <a className="skip-link" href="#content">
        {t('shell.skipToContent')}
      </a>
      <aside className="sidebar" aria-label={t('shell.mainNavigation')}>
        <div className="brand">
          <div className="logo">{t('logoMark')}</div>
          <div>
            <span>{t('app')}</span>
          </div>
        </div>
        <nav className="nav">
          {NAV.map((group) => ({
            ...group,
            items: group.items.filter((i) => !i.anyOf || i.anyOf.some((code) => can(code))),
          }))
            .filter((group) => group.items.length > 0)
            .map((group) => (
              <div key={group.groupKey ?? 'top'}>
                {group.groupKey && (
                  <div className="nav-group">{t(`menu:group.${group.groupKey}`)}</div>
                )}
                {group.items.map((item) => (
                  <NavLink
                    key={item.id}
                    to={item.path}
                    end={item.path === '/'}
                    data-nav={item.id}
                    onClick={() => setNavOpen(false)}
                  >
                    <Icon name={item.icon} />
                    {t(`menu:item.${item.labelKey}`)}
                  </NavLink>
                ))}
              </div>
            ))}
        </nav>
        <ThemeSwitcher />
      </aside>
      {navOpen && <div className="backdrop" onClick={() => setNavOpen(false)} aria-hidden="true" />}

      <div className="main">
        <header className="header">
          <button
            type="button"
            className="icon-btn menu-btn"
            aria-label={navOpen ? t('shell.closeMenu') : t('shell.menu')}
            aria-expanded={navOpen}
            onClick={() => setNavOpen((v) => !v)}
          >
            <Icon name="menu" />
          </button>
          <OrgSwitcher />
          {/* FUTURE(8.6): global search */}
          <div className="search">
            <Icon name="search" />
            <input
              type="search"
              placeholder={t('shell.searchPlaceholder')}
              aria-label={t('shell.search')}
            />
          </div>
          <div className="spacer" />
          <LanguageToggle />
          {/* FUTURE(2.3): notification dropdown */}
          <button type="button" className="icon-btn" aria-label={t('shell.notifications')}>
            <Icon name="bell" />
            {notificationCount > 0 && (
              <span className="dot">{localizeDigits(notificationCount, i18n.language)}</span>
            )}
          </button>
          <Dropdown
            trigger={['click']}
            menu={{
              items: [
                { key: 'profile', label: t('shell.profile') },
                { key: 'preferences', label: t('shell.preferences') },
                { type: 'divider' },
                { key: 'signout', label: t('shell.signOut'), icon: <Icon name="logout" /> },
              ],
              onClick: ({ key }) => {
                if (key === 'profile') void navigate('/profile');
                if (key === 'preferences') void navigate('/preferences');
                if (key === 'signout') void signOut();
              },
            }}
          >
            <button
              type="button"
              className="user"
              aria-label={t('shell.user')}
              data-testid="user-menu"
            >
              <span className="avatar">{initials(name)}</span>
              <div>
                <b>{name}</b>
                <small>{me.data?.profile.designation || t('shell.userNote')}</small>
              </div>
            </button>
          </Dropdown>
        </header>
        <main className="content" id="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
