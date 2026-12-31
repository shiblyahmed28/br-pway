import { latinDigits } from '@/i18n/digits';
import type { ReactNode } from 'react';
import { useNavigate } from 'react-router';
import { errorText } from '@/api/errors';
import { MIcon } from './MIcon';
import type { MIconName } from './MIcon';
import { useWords } from './words';
import type { ChipTone } from './words';

/** The green page head. With `back` it is the flat one of an inner page. */
export function Head({
  title,
  sub,
  back,
  lead,
  children,
}: {
  title: ReactNode;
  sub?: ReactNode;
  back?: string | (() => void);
  lead?: ReactNode;
  children?: ReactNode;
}) {
  const { t } = useWords();
  const navigate = useNavigate();
  return (
    <header className="br-m-head">
      {back !== undefined && (
        <button
          type="button"
          className="br-m-back"
          aria-label={t('goBack')}
          onClick={() => (typeof back === 'function' ? back() : void navigate(back))}
        >
          <MIcon name="back" size={22} />
        </button>
      )}
      {lead}
      <div className="grow">
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      {children}
    </header>
  );
}

export function Chip({ tone, children }: { tone: ChipTone; children: ReactNode }) {
  return <span className={`br-m-chip ${tone}`}>{children}</span>;
}

export function Pic({ icon, tone = 'green' }: { icon: MIconName; tone?: string }) {
  return (
    <span className={`br-m-pic ${tone}`}>
      <MIcon name={icon} size={22} />
    </span>
  );
}

/** Choice chips: one answer, or several with `many`. */
export function Choices({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: { value: string; label: string }[];
  value: string[];
  onChange: (value: string) => void;
}) {
  return (
    <div className="br-m-chips" role="group" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={value.includes(o.value)}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** − quantity +. The number can be typed too; a rail length (feet and inches) is typed only. */
export function Stepper({
  label,
  value,
  onChange,
  max,
  typed = false,
  onRemove,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  max?: number;
  typed?: boolean;
  /** Minus down to nothing takes the row away; typing a 0 (as in 0.5) does not. */
  onRemove?: () => void;
}) {
  const { t, digits } = useWords();
  const now = Number(value) || 0;
  const to = (n: number) => onChange(String(Math.max(0, max === undefined ? n : Math.min(n, max))));
  const box = (
    <input
      aria-label={label}
      inputMode={typed ? 'text' : 'decimal'}
      placeholder={typed ? `0'-0"` : '0'}
      value={digits(value)}
      onChange={(e) => onChange(typed ? e.target.value : latin(e.target.value))}
    />
  );
  if (typed) return <div className="br-m-stepper typed">{box}</div>;
  return (
    <div className="br-m-stepper">
      <button
        type="button"
        aria-label={t('less', { what: label })}
        onClick={() => (onRemove && now <= 1 ? onRemove() : to(now - 1))}
      >
        −
      </button>
      {box}
      <button type="button" aria-label={t('more', { what: label })} onClick={() => to(now + 1)}>
        +
      </button>
    </div>
  );
}

/** Bangla digits typed on a Bangla keyboard count as numbers; anything else that is no number is dropped. */
export const latin = (text: string): string => latinDigits(text).replace(/[^\d.]/g, '');

export function Note({ children }: { children: ReactNode }) {
  return <div className="br-m-card br-m-note">{children}</div>;
}

/** Loading, failed or empty: the one line a list shows instead of its rows. */
export function ListState({
  query,
  empty,
  text,
}: {
  query: { isLoading: boolean; error: unknown; refetch: () => unknown };
  empty: boolean;
  text: string;
}) {
  const { t } = useWords();
  if (query.isLoading) return <p className="br-m-state">{t('loading')}</p>;
  if (query.error)
    return (
      <div className="br-m-state" role="alert">
        <p>{errorText(query.error)}</p>
        <button type="button" className="br-m-btn out" onClick={() => void query.refetch()}>
          {t('retry')}
        </button>
      </div>
    );
  return empty ? <p className="br-m-state">{text}</p> : null;
}
