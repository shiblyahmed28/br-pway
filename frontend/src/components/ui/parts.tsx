import type { ReactNode } from 'react';
import { useId } from 'react';
import { useTranslation } from 'react-i18next';
import { latinDigits, localizeDigits } from '@/i18n/digits';
import './ui.css';

// The shared parts of docs/mockup/theme.html. Every one of them is shown on /dev/ui.

/** A white sheet with a line round it. `pad` for text and fields; a table or list goes to the edge. */
export function Sheet({
  title,
  note,
  action,
  pad,
  children,
}: {
  title?: string;
  note?: string;
  action?: ReactNode;
  pad?: boolean;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section className="ui-sheet" aria-labelledby={title ? id : undefined}>
      {title && (
        <div className="ui-hd">
          <div>
            <h2 id={id}>{title}</h2>
            {note && <p className="ui-sm">{note}</p>}
          </div>
          {action && <div>{action}</div>}
        </div>
      )}
      {pad ? <div className={title ? 'ui-pad below' : 'ui-pad'}>{children}</div> : children}
    </section>
  );
}

/** A list on the left and the paper that is open on the right. */
export function Register({ list, paper }: { list: ReactNode; paper: ReactNode }) {
  return (
    <div className="ui-split">
      <div className="ui-stack">{list}</div>
      <div className="ui-stack">{paper}</div>
    </div>
  );
}

export type Tone = 'good' | 'wait' | 'bad' | 'off';

/** The state of a paper: a dot and a word. The word says it, the colour only helps. */
export function StateDot({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={`ui-lamp ${tone}`}>{children}</span>;
}

/** A line that says what needs attention, or that something went well. */
export function Notice({ tone, children }: { tone: 'good' | 'wait' | 'bad'; children: ReactNode }) {
  return (
    <div className={`ui-notice ${tone}`} role={tone === 'bad' ? 'alert' : 'note'}>
      {children}
    </div>
  );
}

/** Names and values, one under the other. An empty value is said in words. */
export function KeyValue({ rows }: { rows: [name: string, value: ReactNode][] }) {
  const { t } = useTranslation();
  return (
    <dl className="ui-kv">
      {rows.map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value === null || value === undefined || value === '' ? t('noData') : value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** How much, with a button on each side. Digits are shown in the language of the screen and may be typed in both. */
export function QtyStepper({
  label,
  value,
  onChange,
  step = 1,
  max,
  disabled,
}: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  step?: number;
  max?: number;
  disabled?: boolean;
}) {
  const { t, i18n } = useTranslation();
  const set = (n: number) => onChange(Math.min(Math.max(0, n), max ?? Number.MAX_SAFE_INTEGER));
  return (
    <div className="ui-q" role="group" aria-label={label}>
      <button
        type="button"
        aria-label={t('ui.less')}
        disabled={disabled || value <= 0}
        onClick={() => set(value - step)}
      >
        −
      </button>
      <input
        inputMode="numeric"
        aria-label={label}
        disabled={disabled}
        value={localizeDigits(value, i18n.language)}
        onFocus={(e) => e.target.select()}
        onChange={(e) => {
          const digits = latinDigits(e.target.value).replace(/\D/g, '').slice(0, 9);
          set(Number(digits || 0));
        }}
      />
      <button
        type="button"
        aria-label={t('ui.more')}
        disabled={disabled || (max !== undefined && value >= max)}
        onClick={() => set(value + step)}
      >
        +
      </button>
    </div>
  );
}

/** The code of an SMS or e-mail: one field, drawn as six boxes. One field, so that Tab leaves it, a code can be pasted
 *  and the phone can fill it in. */
export function OtpBox({
  label,
  value,
  onChange,
  disabled,
}: {
  label: string;
  value: string;
  onChange: (code: string) => void;
  disabled?: boolean;
}) {
  const { i18n } = useTranslation();
  return (
    <div className="ui-otp">
      <input
        inputMode="numeric"
        autoComplete="one-time-code"
        aria-label={label}
        disabled={disabled}
        value={localizeDigits(value, i18n.language)}
        onChange={(e) => onChange(latinDigits(e.target.value).replace(/\D/g, '').slice(0, 6))}
      />
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <b key={i} aria-hidden="true" className={i === value.length ? 'next' : undefined}>
          {localizeDigits(value[i] ?? '', i18n.language)}
        </b>
      ))}
    </div>
  );
}

/** The steps of a paper, as stations on a line. `now` is where it stands. */
export function StepTrack({
  label,
  steps,
  now,
}: {
  label: string;
  steps: { title: string; note?: string }[];
  now: number;
}) {
  return (
    <ol className="ui-steps" aria-label={label} style={{ '--n': steps.length } as never}>
      {steps.map((s, i) => (
        <li
          key={s.title}
          className={i === now ? 'now' : i > now ? 'next' : undefined}
          aria-current={i === now ? 'step' : undefined}
        >
          <b>{s.title}</b>
          {s.note}
        </li>
      ))}
    </ol>
  );
}

/** How full: blue is enough, yellow is low, red is out. */
export function Bar({
  label,
  value,
  of,
  tone = 'good',
}: {
  label: string;
  value: number;
  of: number;
  tone?: 'good' | 'wait' | 'bad';
}) {
  const share = of > 0 ? Math.min(100, Math.max(0, (value / of) * 100)) : 0;
  return (
    <div
      className="ui-bar"
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={of}
      aria-valuenow={Math.min(value, of)}
    >
      <i className={tone} style={{ width: `${Math.max(1, share)}%` }} />
    </div>
  );
}

/** A figure on a tile, with what it was before and where it should be. It is a button when it opens something. */
export function KpiTile({
  name,
  value,
  unit,
  state,
  tone = 'off',
  trend,
  onOpen,
}: {
  name: string;
  value: string;
  unit?: string;
  state?: string;
  tone?: Tone;
  /** The last months, for the small line. */
  trend?: number[];
  onOpen?: () => void;
}) {
  const body = (
    <>
      <span className="ui-kpi-name">{name}</span>
      <span className="ui-kpi-value">
        {value}
        {unit === '%' ? unit : unit && <small> {unit}</small>}
      </span>
      <span className="ui-kpi-foot">
        {state && <StateDot tone={tone}>{state}</StateDot>}
        {trend && trend.length > 1 && <Spark values={trend} tone={tone} />}
      </span>
    </>
  );
  return onOpen ? (
    <button type="button" className="ui-kpi" onClick={onOpen}>
      {body}
    </button>
  ) : (
    <div className="ui-kpi">{body}</div>
  );
}
export const KpiRow = ({ children }: { children: ReactNode }) => (
  <div className="ui-kpis">{children}</div>
);

function Spark({ values, tone }: { values: number[]; tone: Tone }) {
  const low = Math.min(...values);
  const range = Math.max(...values) - low || 1;
  const at = values.map((v, i) => [
    2 + (i * 116) / (values.length - 1),
    30 - ((v - low) / range) * 26,
  ]);
  const [x, y] = at[at.length - 1] ?? [0, 0];
  return (
    <svg width="122" height="34" viewBox="0 0 122 34" aria-hidden="true">
      <polyline points={at.join(' ')} fill="none" stroke="var(--field)" strokeWidth="2" />
      <circle cx={x} cy={y} r="4" fill={tone === 'bad' ? 'var(--red)' : 'var(--rail)'} />
    </svg>
  );
}

/** A BR paper on the screen. Its text is always Bangla; who signs stands at the foot. */
export function PaperFrame({
  label,
  signs,
  children,
}: {
  label: string;
  signs?: string[];
  children: ReactNode;
}) {
  return (
    <article className="ui-paper" lang="bn" aria-label={label} tabIndex={0}>
      {children}
      {signs && signs.length > 0 && (
        <div className="ui-sig">
          {signs.map((s) => (
            <span key={s}>{s}</span>
          ))}
        </div>
      )}
    </article>
  );
}
