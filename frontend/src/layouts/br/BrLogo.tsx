import { useState } from 'react';
import { useTranslation } from 'react-i18next';

/** The BR logo from /br/br-logo.png. If the file is missing, a neutral placeholder (never an imitation of the logo). */
export function BrLogo({ src }: { src: string }) {
  const { t } = useTranslation('br-shell');
  const [failed, setFailed] = useState(false);
  if (failed || !src)
    return (
      <span className="br-logo br-logo-placeholder" role="img" aria-label={t('logoPlaceholder')}>
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <path
            d="M6 20 10 4M18 20 14 4M8 9h8M7 14h10"
            fill="none"
            stroke="var(--white)"
            strokeWidth="2"
          />
        </svg>
      </span>
    );
  return (
    <img
      className="br-logo"
      src={src}
      alt={t('logoAlt')}
      data-testid="br-logo"
      onError={() => setFailed(true)}
    />
  );
}
