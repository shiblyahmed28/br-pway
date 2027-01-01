import { Dropdown } from 'antd';
import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useLocation, useNavigate } from 'react-router';
import { localizeDigits } from '@/i18n/digits';
import { isHere } from './menu';
import type { BrMenuEntry, BrMenuGroup, BrMenuSection } from './menu';

/** The row of menu words under the blue bar. On a narrow screen it scrolls, and the open page is brought into view. */
export function MenuRow({ sections, waiting }: { sections: BrMenuSection[]; waiting: number }) {
  const { t, i18n } = useTranslation('br-shell');
  const at = useLocation();
  const navigate = useNavigate();
  const row = useRef<HTMLElement>(null);
  const of = (group: BrMenuGroup) => sections.find((s) => s.group === group)?.entries ?? [];

  useEffect(() => {
    const nav = row.current;
    const here = nav?.querySelector<HTMLElement>('.on');
    if (!nav || !here) return;
    const right = here.offsetLeft + here.offsetWidth;
    if (here.offsetLeft < nav.scrollLeft || right > nav.scrollLeft + nav.clientWidth)
      nav.scrollLeft = here.offsetLeft - 20;
  }, [at.pathname, sections.length]);

  const word = (e: BrMenuEntry) => {
    const here = isHere(e, at);
    return (
      <Link
        key={e.key}
        to={e.route}
        data-nav={e.key}
        className={here ? 'on' : undefined}
        aria-current={here ? 'page' : undefined}
      >
        {t(e.label_key)}
        {e.badgeSource === 'approvals.pending' && waiting > 0 && (
          <span
            className="br-nav-badge"
            aria-label={t('waitingBadge', { n: localizeDigits(waiting, i18n.language) })}
          >
            {localizeDigits(waiting, i18n.language)}
          </span>
        )}
      </Link>
    );
  };
  const list = (group: BrMenuGroup, label: string) => {
    const entries = of(group);
    if (entries.length === 0) return null;
    const here = entries.filter((e) => isHere(e, at));
    return (
      <Dropdown
        trigger={['click']}
        menu={{
          selectedKeys: here.map((e) => e.key),
          items: entries.map((e) => ({ key: e.key, label: t(e.label_key) })),
          onClick: ({ key }) => {
            const entry = entries.find((e) => e.key === key);
            if (entry) void navigate(entry.route);
          },
        }}
      >
        <button type="button" className={here.length ? 'on' : undefined} aria-haspopup="menu">
          {t(label)}
        </button>
      </Dropdown>
    );
  };

  return (
    <nav className="br-nav" aria-label={t('mainNavigation')} ref={row}>
      {of('row').map(word)}
      {list('more', 'more')}
      {list('admin', 'settings')}
    </nav>
  );
}
