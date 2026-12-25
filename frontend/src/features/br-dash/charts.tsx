/** Small SVG charts (no chart library), drawn like docs/mockup/theme.html. Colours are the BR token variables. */
import { Link } from 'react-router';
import { formatAmount, formatNumber } from '../br-common/format';

const POOL_VAR: Record<string, string> = {
  IMP: 'var(--pool-imp)',
  SAR: 'var(--pool-sar)',
  CON: 'var(--pool-con)',
  PET: 'var(--pool-pet)',
  RLF: 'var(--pool-rlf)',
};
const SPARE = ['var(--g-700)', 'var(--blue-600)', 'var(--orange-600)', 'var(--violet-600)'];
export const poolColor = (code: string, index: number): string =>
  POOL_VAR[code] ?? SPARE[index % SPARE.length] ?? 'var(--g-700)';

export interface Bars {
  label: string;
  a: number;
  b: number;
}

/** Two bars per month (receipts in green, issues in orange). */
export function TrendBars({
  rows,
  lang,
  names,
  width: w = 640,
}: {
  rows: Bars[];
  lang: string;
  names: [string, string];
  /** Drawing width; a phone needs a smaller one, or the labels shrink with the picture. */
  width?: number;
}) {
  const h = 220;
  const pad = { l: 56, r: 10, t: 10, b: 28 };
  const iw = w - pad.l - pad.r;
  const ih = h - pad.t - pad.b;
  const top = Math.max(1, ...rows.flatMap((r) => [r.a, r.b]));
  const gw = iw / Math.max(1, rows.length);
  const bw = Math.min(18, (gw - 12) / 2);
  const y = (v: number) => pad.t + ih - (v / top) * ih;
  return (
    <svg
      className="br-dash-chart"
      viewBox={`0 0 ${w} ${h}`}
      width="100%"
      role="img"
      aria-label={`${names[0]} / ${names[1]}`}
    >
      {[0, 1, 2, 3, 4].map((k) => (
        <g key={k}>
          <line x1={pad.l} x2={w - pad.r} y1={y((top * k) / 4)} y2={y((top * k) / 4)} />
          <text x={pad.l - 8} y={y((top * k) / 4) + 4} textAnchor="end">
            {formatAmount((top * k) / 4, lang)}
          </text>
        </g>
      ))}
      {rows.map((r, i) => {
        const x0 = pad.l + i * gw + (gw - bw * 2 - 4) / 2;
        return (
          <g key={r.label}>
            <rect
              x={x0}
              y={y(r.a)}
              width={bw}
              height={pad.t + ih - y(r.a)}
              rx={3}
              fill="var(--g-700)"
            >
              <title>{`${names[0]}: ${formatNumber(r.a, lang)}`}</title>
            </rect>
            <rect
              x={x0 + bw + 4}
              y={y(r.b)}
              width={bw}
              height={pad.t + ih - y(r.b)}
              rx={3}
              fill="var(--orange-600)"
            >
              <title>{`${names[1]}: ${formatNumber(r.b, lang)}`}</title>
            </rect>
            <text x={pad.l + i * gw + gw / 2} y={h - 8} textAnchor="middle">
              {r.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export interface Part {
  key: string;
  value: number;
  color: string;
}

export function Donut({ parts, centre }: { parts: Part[]; centre: string }) {
  const total = parts.reduce((s, p) => s + p.value, 0);
  const size = 170;
  const r = size / 2 - 14;
  const c = size / 2;
  const whole = 2 * Math.PI * r;
  const starts = parts.map((_, i) =>
    parts.slice(0, i).reduce((sum, p) => sum + (total ? (whole * p.value) / total : 0), 0),
  );
  return (
    <svg
      className="br-dash-chart"
      viewBox={`0 0 ${size} ${size}`}
      width={size}
      height={size}
      role="img"
      aria-label={centre}
    >
      {parts.map((p, i) => {
        const len = total ? (whole * p.value) / total : 0;
        const node = (
          <circle
            key={p.key}
            cx={c}
            cy={c}
            r={r}
            fill="none"
            stroke={p.color}
            strokeWidth={24}
            strokeDasharray={`${len} ${whole - len}`}
            strokeDashoffset={-(starts[i] ?? 0)}
            transform={`rotate(-90 ${c} ${c})`}
          >
            <title>{p.key}</title>
          </circle>
        );
        return node;
      })}
      <text x={c} y={c + 5} textAnchor="middle" className="br-dash-donut-label">
        {centre}
      </text>
    </svg>
  );
}

/** Horizontal bars, one row per item. */
export function HBars({
  rows,
  lang,
}: {
  rows: { label: string; value: number; to?: string }[];
  lang: string;
}) {
  const top = Math.max(1, ...rows.map((r) => r.value));
  return (
    <ul className="br-dash-hbars">
      {rows.map((r, i) => (
        <li key={`${r.label}-${i}`}>
          <span className="br-dash-hbar-label">
            {r.to ? <Link to={r.to}>{r.label}</Link> : r.label}
          </span>
          <span className="br-dash-hbar-track">
            <span className="br-dash-hbar-fill" style={{ width: `${(r.value / top) * 100}%` }} />
          </span>
          <span className="br-dash-hbar-n">{formatNumber(r.value, lang)}</span>
        </li>
      ))}
    </ul>
  );
}
