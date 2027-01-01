import { Popover } from 'antd';
import { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { NavLink } from 'react-router';
import { useAuth } from '@/auth/AuthProvider';
import { setLanguage } from '@/i18n';
import { BR_FONT_SIZE } from '@/theme/br/tokens';
import type { BrMenuEntry } from './menu';

interface Props {
  name: string;
  role: string;
  entries: BrMenuEntry[];
  size: number;
  onSize: (size: number) => void;
}

/** The menu behind the name: text size, language, own pages, sign out. */
export function PersonMenu({ name, role, entries, size, onSize }: Props) {
  const { t, i18n } = useTranslation('br-shell');
  const { signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  const close = () => setOpen(false);
  const sizes = [
    ['smaller', 'sizeDown', size - 1],
    ['normal', 'sizeNormal', BR_FONT_SIZE.default],
    ['larger', 'sizeUp', size + 1],
  ] as const;
  const panel = (
    <div
      className="br-person"
      role="group"
      aria-label={t('user')}
      onKeyDown={(e) => {
        if (e.key !== 'Escape') return;
        close();
        opener.current?.focus();
      }}
    >
      <div className="br-person-set">
        <span>{t('textSize')}</span>
        <div role="group" aria-label={t('textSize')}>
          {sizes.map(([label, sign, to]) => (
            <button key={label} type="button" aria-label={t(label)} onClick={() => onSize(to)}>
              {t(sign)}
            </button>
          ))}
        </div>
      </div>
      <div className="br-person-set">
        <span>{t('language')}</span>
        <div role="group" aria-label={t('language')}>
          {(['bn', 'en'] as const).map((lang) => (
            <button
              key={lang}
              type="button"
              lang={lang}
              aria-pressed={(i18n.language === 'bn' ? 'bn' : 'en') === lang}
              onClick={() => setLanguage(lang)}
            >
              {t(lang === 'bn' ? 'langBn' : 'langEn')}
            </button>
          ))}
        </div>
      </div>
      <NavLink to="/br/messages" onClick={close}>
        {t('myMessages')}
      </NavLink>
      {entries.map((e) => (
        <NavLink key={e.key} to={e.route} onClick={close}>
          {t(e.label_key)}
        </NavLink>
      ))}
      <button type="button" className="br-person-out" onClick={() => void signOut()}>
        {t('signOut')}
      </button>
    </div>
  );
  return (
    <Popover
      trigger="click"
      placement="bottomRight"
      arrow={false}
      open={open}
      onOpenChange={setOpen}
      content={panel}
      styles={{ container: { padding: 0 } }}
    >
      <button
        ref={opener}
        type="button"
        className="br-top-btn br-user"
        aria-haspopup="true"
        aria-expanded={open}
        data-testid="user-menu"
      >
        <b>{name}</b>
        <small>{role}</small>
      </button>
    </Popover>
  );
}
