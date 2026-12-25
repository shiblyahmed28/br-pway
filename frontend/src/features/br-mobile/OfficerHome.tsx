import { Link } from 'react-router';
import { useDashboard } from '@/api/brDash';
import { useMyScope } from '@/api/brScope';
import { useCan } from '@/auth/useCan';
import { formatNumber, formatTaka } from '@/features/br-common/format';
import { TrendCard } from '@/features/br-dash/cards';
import { registerBrDashStrings } from '@/features/br-dash/i18n';
import '@/features/br-dash/br-dash.css';
import { MIcon } from './MIcon';
import { Chip, Head, ListState } from './parts';
import { Stat } from './StoreHome';
import { WaitingList } from './WaitingList';
import { useWords } from './words';

registerBrDashStrings();

/** Screen 9: the stores a person watches over, in short. */
export default function OfficerHome() {
  const { t, pick, lang } = useWords();
  const can = useCan();
  const scope = useMyScope();
  const type = scope.data?.dashboard_type ?? undefined;
  const dash = useDashboard(type, []);
  const d = dash.data;
  const kpi = (key: string) => Number(d?.kpis?.find((k) => k.key === key)?.value ?? 0);
  const stores = [...(d?.stores ?? [])].sort((a, b) => b.out - a.out || b.below - a.below);
  const most = Math.max(1, ...stores.map((s) => Number(s.value)));
  return (
    <>
      <Head
        title={pick(scope.data?.title?.name_bn, scope.data?.title?.name_en) || t('appName')}
        sub={t('officer.stores', { n: formatNumber(d?.offices.length ?? 0, lang) })}
      />
      <div className="br-m-body">
        {type && <ListState query={dash} empty={false} text="" />}
        {d?.kpis && (
          <div className="br-m-stats">
            <Stat
              value={formatTaka(kpi('stock_value'), lang)}
              label={t('kpi.value')}
              tone="green"
            />
            <Stat
              value={formatNumber(kpi('below_reorder'), lang)}
              label={t('kpi.below')}
              tone="red"
            />
            <Stat value={formatNumber(kpi('pending'), lang)} label={t('kpi.pending')} tone="gold" />
          </div>
        )}
        {stores.length > 0 && (
          <section className="br-m-card">
            <b>{t('officer.byStore')}</b>
            <ul className="br-m-bars">
              {stores.map((s) => (
                <li key={s.key}>
                  <span>{pick(s.name_bn, s.name_en)}</span>
                  <small>{formatTaka(Number(s.value), lang)}</small>
                  <i style={{ width: `${(Number(s.value) / most) * 100}%` }} />
                  {s.out > 0 ? (
                    <Chip tone="red">{t('officer.out', { n: formatNumber(s.out, lang) })}</Chip>
                  ) : (
                    s.below > 0 && (
                      <Chip tone="gold">
                        {t('officer.below', { n: formatNumber(s.below, lang) })}
                      </Chip>
                    )
                  )}
                </li>
              ))}
            </ul>
          </section>
        )}
        {d?.trend && <TrendCard data={d} lang={lang} phone />}
        {d?.returns && (
          <div className="br-m-card">
            <b>{t('officer.returns')}</b>
            <small>
              {t('officer.returnsOf', {
                n: formatNumber(d.returns.submitted, lang),
                of: formatNumber(d.returns.of, lang),
              })}
            </small>
          </div>
        )}
        <h2>{t('approve.waiting')}</h2>
        <WaitingList limit={10} />
        {can('br.map.view') && (
          <Link to="/br/map" className="br-m-btn out">
            <MIcon name="map" size={18} /> {t('officer.map')}
          </Link>
        )}
      </div>
    </>
  );
}
