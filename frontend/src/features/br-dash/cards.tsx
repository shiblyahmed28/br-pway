import { Tag } from 'antd';
import type { TFunction } from 'i18next';
import { Link } from 'react-router';
import { useTranslation } from 'react-i18next';
import type { Dashboard, DashKpi } from '@/api/brDash';
import { Icon } from '@/layouts/icons';
import type { IconName } from '@/layouts/icons';
import { localizeDigits } from '@/i18n/digits';
import { formatDateTime } from '@/components/datetime';
import { formatMonth } from '@/features/br-common/date';
import { formatNumber, formatTaka } from '../br-common/format';
import { HBars, TrendBars, Donut, poolColor } from './charts';
import { BR_DASH_NS } from './i18n';

/** `br_org.role.updated` reads as "Role: changed", in the language in use. A code without a name keeps its own words. */
export function auditWords(action: string, t: TFunction): string {
  const parts = action.split('.');
  const did = parts.at(-1) ?? '';
  const of = parts.length > 2 ? parts.slice(1, -1).join('_') : (parts[0] ?? '');
  const names = [
    t(`auditOf.${of}`, { defaultValue: '' }),
    t(`auditDid.${did}`, { defaultValue: '' }),
  ];
  if (names.every(Boolean)) return names.join(': ');
  const words = parts.slice(-2).join(' ').replace(/_/g, ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

const num = (v: number | string | null | undefined): number => Number(v ?? 0);
const qty = (v: number, lang: string) => formatNumber(v, lang, Number.isInteger(v) ? 0 : 3);

export function KpiCard({ kpi, lang }: { kpi: DashKpi; lang: string }) {
  const { t } = useTranslation(BR_DASH_NS);
  const value = num(kpi.value);
  const text =
    kpi.key === 'stock_value'
      ? formatTaka(value, lang)
      : kpi.key === 'returns'
        ? `${formatNumber(value, lang)} ${t('of')} ${formatNumber(kpi.of ?? 0, lang)}`
        : formatNumber(value, lang);
  const tone =
    kpi.key === 'out_of_stock' || kpi.key === 'below_reorder'
      ? value > 0
        ? kpi.key === 'out_of_stock'
          ? 'alert'
          : 'warn'
        : ''
      : '';
  return (
    <Link className={`br-dash-kpi ${tone}`} to={kpi.link}>
      <small>{t(`kpi.${kpi.key}`)}</small>
      <strong>{text}</strong>
    </Link>
  );
}

export interface Tile {
  key: string;
  to: string;
  icon: IconName;
  permission: string;
}

export function Tiles({ tiles, can }: { tiles: Tile[]; can: (p: string) => boolean }) {
  const { t } = useTranslation(BR_DASH_NS);
  return (
    <div className="br-dash-tiles">
      {tiles
        .filter((x) => can(x.permission))
        .map((x) => (
          <Link key={x.key} className="br-dash-tile" to={x.to}>
            <span className="ic">
              <Icon name={x.icon} size={24} />
            </span>
            <span>
              <strong>{t(`tiles.${x.key}.0`)}</strong>
              <small>{t(`tiles.${x.key}.1`)}</small>
            </span>
          </Link>
        ))}
    </div>
  );
}

export function ReturnBanner({ data, lang }: { data: Dashboard; lang: string }) {
  const { t } = useTranslation(BR_DASH_NS);
  const first = data.alerts?.[0];
  if (!first) return null;
  return (
    <div className="br-dash-banner" role="alert">
      <div>
        <strong>{t('alert.title', { month: formatMonth(first.month, lang) })}</strong>{' '}
        {t('alert.body', {
          office: lang === 'bn' ? first.name_bn : first.name_en,
          due: localDate(first.due_on, lang),
        })}{' '}
        {first.late ? <b>{t('alert.late')}</b> : null}
      </div>
      <Link to={first.link}>{t('alert.open')}</Link>
    </div>
  );
}

const localDate = (iso: string, lang: string) => {
  const [y, m, d] = iso.split('-');
  return localizeDigits(`${d}.${m}.${y}`, lang);
};

/** `phone`: the last six months, drawn so that the labels stay readable at 360 px. */
export function TrendCard({
  data,
  lang,
  phone = false,
}: {
  data: Dashboard;
  lang: string;
  phone?: boolean;
}) {
  const { t } = useTranslation(BR_DASH_NS);
  const rows = (data.trend ?? []).slice(phone ? -6 : 0).map((m) => ({
    label: localizeDigits(
      m.month.slice(5) === '01' ? `${m.month.slice(5)}/${m.month.slice(2, 4)}` : m.month.slice(5),
      lang,
    ),
    a: num(m.receipts),
    b: num(m.issues),
  }));
  return (
    <div className="br-dash-card">
      <h3>{t(phone ? 'trend.titleShort' : 'trend.title')}</h3>
      {rows.length === 0 ? (
        <p className="br-dash-muted">{t('trend.empty')}</p>
      ) : (
        <>
          <TrendBars
            rows={rows}
            lang={lang}
            names={[t('trend.receipts'), t('trend.issues')]}
            width={phone ? 340 : undefined}
          />
          <table className="br-dash-sr">
            <caption>{t('trend.title')}</caption>
            <thead>
              <tr>
                <th>{t('trend.month')}</th>
                <th>{t('trend.receipts')}</th>
                <th>{t('trend.issues')}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.label}>
                  <td>{r.label}</td>
                  <td>{formatNumber(r.a, lang)}</td>
                  <td>{formatNumber(r.b, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="br-dash-legend">
            <span>
              <i style={{ background: 'var(--g-700)' }} />
              {t('trend.receipts')}
            </span>
            <span>
              <i style={{ background: 'var(--orange-600)' }} />
              {t('trend.issues')}
            </span>
          </div>
        </>
      )}
    </div>
  );
}

export function PoolCard({ data, lang }: { data: Dashboard; lang: string }) {
  const { t } = useTranslation(BR_DASH_NS);
  const pools = (data.by_pool ?? []).filter((p) => num(p.value) > 0);
  const parts = pools.map((p, i) => ({
    key: p.pool,
    value: num(p.value),
    color: poolColor(p.pool, i),
  }));
  const total = pools.reduce((s, p) => s + num(p.value), 0);
  return (
    <div className="br-dash-card">
      <h3>{t('pool.title')}</h3>
      {pools.length === 0 ? (
        <p className="br-dash-muted">{t('pool.empty')}</p>
      ) : (
        <>
          <Donut parts={parts} centre={formatTaka(total, lang)} />
          <ul>
            {pools.map((p, i) => (
              <li key={p.pool}>
                <i
                  className="br-dash-swatch"
                  style={{
                    background: poolColor(p.pool, i),
                    display: 'inline-block',
                    width: 10,
                    height: 10,
                    borderRadius: 2,
                    marginRight: 6,
                  }}
                />
                <Link to={p.link}>{(lang === 'bn' ? p.name_bn : p.name_en) || p.pool}</Link> ·{' '}
                {formatTaka(num(p.value), lang)}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

export function ValueCard({
  title,
  rows,
  lang,
}: {
  title: string;
  rows: { code: string; name_bn: string; name_en: string; value: number | string }[];
  lang: string;
}) {
  return (
    <div className="br-dash-card">
      <h3>{title}</h3>
      <HBars
        rows={rows.map((r) => ({
          label: (lang === 'bn' ? r.name_bn : r.name_en) || r.code,
          value: num(r.value),
        }))}
        lang={lang}
      />
    </div>
  );
}

export function TopUsedCard({ data, lang }: { data: Dashboard; lang: string }) {
  const { t } = useTranslation(BR_DASH_NS);
  const rows = data.top_used ?? [];
  return (
    <div className="br-dash-card">
      <h3>{t('top.title')}</h3>
      {rows.length === 0 ? (
        <p className="br-dash-muted">{t('top.empty')}</p>
      ) : (
        <HBars
          rows={rows.map((r) => ({
            label: (lang === 'bn' ? r.name_bn : r.name_en) || r.item_code,
            value: num(r.qty),
            to: r.link,
          }))}
          lang={lang}
        />
      )}
    </div>
  );
}

function Spark({ values }: { values: number[] }) {
  if (values.length < 2) return <span aria-hidden="true">–</span>;
  const lo = Math.min(...values);
  const span = Math.max(...values) - lo || 1;
  const pts = values
    .map((v, i) => `${(i / (values.length - 1)) * 60},${16 - ((v - lo) / span) * 14 - 1}`)
    .join(' ');
  return (
    <svg width="60" height="16" role="img" aria-label={values.join(', ')}>
      <polyline points={pts} fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

export function StoresCard({ data, lang }: { data: Dashboard; lang: string }) {
  const { t } = useTranslation(BR_DASH_NS);
  const bn = lang === 'bn';
  return (
    <div className="br-dash-card">
      <h3>{t('stores.title')}</h3>
      <div className="br-dash-scroll">
        <table className="br-dash-table">
          <thead>
            <tr>
              <th>{t('stores.name')}</th>
              <th className="num">{t('stores.value')}</th>
              <th className="num">{t('stores.lines')}</th>
              <th className="num">{t('stores.below')}</th>
              <th className="num">{t('stores.out')}</th>
              <th>{t('stores.trend')}</th>
            </tr>
          </thead>
          <tbody>
            {(data.stores ?? []).map((s) => (
              <tr key={s.office}>
                <td>
                  {bn ? s.name_bn : s.name_en}{' '}
                  {s.live === false && <Tag>{t('stores.notStarted')}</Tag>}
                </td>
                <td className="num">{formatTaka(num(s.value), lang)}</td>
                <td className="num">{formatNumber(s.lines, lang)}</td>
                <td className="num">{formatNumber(s.below, lang)}</td>
                <td className="num">{formatNumber(s.out, lang)}</td>
                <td>
                  <Spark values={s.spark ?? []} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function ReturnsCard({ data, lang }: { data: Dashboard; lang: string }) {
  const { t } = useTranslation(BR_DASH_NS);
  const r = data.returns;
  const byDen = data.returns_by_den;
  if (!r && !byDen) return null;
  return (
    <div className="br-dash-card">
      <h3>{t('returns.title', { month: formatMonth((r ?? byDen?.[0])?.month ?? '', lang) })}</h3>
      {r ? (
        <p>
          {t('returns.submitted', {
            n: formatNumber(r.submitted, lang),
            of: formatNumber(r.of, lang),
          })}
          {r.late > 0 ? ` · ${t('returns.late', { n: formatNumber(r.late, lang) })}` : ''}{' '}
          <Link to={r.link}>{t('returns.open')}</Link>
        </p>
      ) : null}
      {byDen ? (
        <>
          <h4>{t('returns.byDen')}</h4>
          <ul>
            {byDen.map((d) => (
              <li key={d.den}>
                {(lang === 'bn' ? d.name_bn : d.name_en) || d.den}:{' '}
                {t('returns.submitted', {
                  n: formatNumber(d.submitted, lang),
                  of: formatNumber(d.of, lang),
                })}
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </div>
  );
}

export function PendingCard({ data, lang }: { data: Dashboard; lang: string }) {
  const { t } = useTranslation(BR_DASH_NS);
  const p = data.pending;
  if (!p) return null;
  return (
    <div className="br-dash-card">
      <h3>
        {t('pending.title')} ({formatNumber(p.count, lang)})
      </h3>
      {p.items.length === 0 ? (
        <p className="br-dash-muted">{t('pending.empty')}</p>
      ) : (
        <ul>
          {p.items.map((i, n) => (
            <li key={`${i.link}-${n}`}>
              <Link to={i.link}>{lang === 'bn' ? i.title_bn : i.title_en}</Link>
              {i.detail_en ? (
                <small className="br-dash-muted">
                  {' '}
                  · {lang === 'bn' ? i.detail_bn : i.detail_en}
                </small>
              ) : null}
            </li>
          ))}
        </ul>
      )}
      <Link className="br-dash-more" to={p.link}>
        {t('pending.all')}
      </Link>
    </div>
  );
}

export function ReorderCard({ data, lang }: { data: Dashboard; lang: string }) {
  const { t } = useTranslation(BR_DASH_NS);
  const rows = data.reorder ?? [];
  return (
    <div className="br-dash-card">
      <h3>{t('reorder.title')}</h3>
      {rows.length === 0 ? (
        <p className="br-dash-muted">{t('reorder.empty')}</p>
      ) : (
        <ul>
          {rows.map((r) => (
            <li key={`${r.office}-${r.item_code}-${r.pool}-${r.grade}`}>
              <span className={`br-dash-tag ${r.out_of_stock ? 'out' : 'low'}`}>
                {r.out_of_stock ? t('reorder.out') : t('reorder.low')}
              </span>{' '}
              {(lang === 'bn' ? r.item_name_bn : r.item_name_en) || r.item_code} ·{' '}
              {t(`stockPool.${r.pool}`, { defaultValue: r.pool })} ·{' '}
              {t(`stockGrade.${r.grade}`, { defaultValue: r.grade })}
              <br />
              <small className="br-dash-muted">
                {lang === 'bn' ? r.office_name_bn : r.office_name_en} ·{' '}
                {t('reorder.left', {
                  n: qty(num(r.unrestricted), lang),
                  level: qty(num(r.reorder_level), lang),
                })}
              </small>
            </li>
          ))}
        </ul>
      )}
      <Link
        className="br-dash-more"
        to={data.reorder_link ?? '/br/reports?open=reorder_out_of_stock'}
      >
        {t('reorder.report')}
      </Link>
    </div>
  );
}

export function DeadStockCard({ data, lang }: { data: Dashboard; lang: string }) {
  const { t } = useTranslation(BR_DASH_NS);
  const d = data.dead_stock;
  if (!d) return null;
  return (
    <div className="br-dash-card">
      <h3>
        {t('dead.title')} · {t('dead.count', { n: formatNumber(d.count, lang) })}
      </h3>
      {d.items.length === 0 ? (
        <p className="br-dash-muted">{t('dead.empty')}</p>
      ) : (
        <ul>
          {d.items.map((i) => (
            <li key={`${i.office}-${i.item_code}-${i.pool}-${i.grade}`}>
              {(lang === 'bn' ? i.name_bn : i.name_en) || i.item_code} ·{' '}
              {lang === 'bn' ? i.office_name_bn : i.office_name_en} ·{' '}
              {t(`stockPool.${i.pool}`, { defaultValue: i.pool })} ·{' '}
              {t(`stockGrade.${i.grade}`, { defaultValue: i.grade })} ·{' '}
              {t('dead.months', { n: formatNumber(i.months, lang) })} ·{' '}
              {formatTaka(num(i.value), lang)}
            </li>
          ))}
        </ul>
      )}
      <Link className="br-dash-more" to={d.link}>
        {t('dead.report')}
      </Link>
    </div>
  );
}

export function AdminCard({ data, lang }: { data: Dashboard; lang: string }) {
  const { t } = useTranslation(BR_DASH_NS);
  const a = data.admin;
  if (!a) return null;
  const rows: [string, number][] = [
    ['offices', a.offices],
    ['users', a.users],
    ['roles', a.roles],
    ['items', a.items],
    ['deliveries', a.deliveries_failed],
    ...(a.failed_logins === null ? [] : ([['logins', a.failed_logins]] as [string, number][])),
    ...(a.failed_logins_unknown == null
      ? []
      : ([['loginsUnknown', a.failed_logins_unknown]] as [string, number][])),
  ];
  return (
    <>
      <div className="br-dash-kpis">
        {rows.map(([k, v]) => (
          <div key={k} className="br-dash-kpi">
            <small>{t(`admin.${k}`)}</small>
            <strong>{formatNumber(v, lang)}</strong>
          </div>
        ))}
      </div>
      <div className="br-dash-card">
        <h3>{t('admin.audit')}</h3>
        {a.audit_tail.length === 0 ? (
          <p className="br-dash-muted">{t('admin.none')}</p>
        ) : (
          <ul>
            {a.audit_tail.map((e, i) => (
              <li key={`${e.at}-${i}`}>
                {auditWords(e.action, t)}{' '}
                <small className="br-dash-muted">· {formatDateTime(e.at, lang)}</small>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
