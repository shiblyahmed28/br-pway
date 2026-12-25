import { Link } from 'react-router';
import { useDashboard } from '@/api/brDash';
import { useMyScope } from '@/api/brScope';
import { useCan } from '@/auth/useCan';
import { formatNumber, formatTaka } from '@/features/br-common/format';
import { MIcon } from './MIcon';
import { ReturnBanner } from '@/features/br-dash/cards';
import { registerBrDashStrings } from '@/features/br-dash/i18n';
import '@/features/br-dash/br-dash.css';
import { Head, ListState } from './parts';
import { ReturnRequests } from './ReturnRequests';
import { WaitingList } from './WaitingList';
import { useWords } from './words';

registerBrDashStrings();

/** Screen 7: the store on one screen: three numbers, quick work, and what waits for an answer. */
export default function StoreHome() {
  const { t, pick, lang } = useWords();
  const can = useCan();
  const scope = useMyScope();
  const type = scope.data?.dashboard_type ?? undefined;
  const dash = useDashboard(type, []);
  const kpi = (key: string) => Number(dash.data?.kpis?.find((k) => k.key === key)?.value ?? 0);
  const office = scope.data?.offices[0];
  return (
    <>
      <Head
        title={pick(scope.data?.person?.name_bn, scope.data?.person?.name_en) || t('appName')}
        sub={office ? `SSAE/WAY ${pick(office.name_bn, office.name_en)}` : undefined}
      />
      <div className="br-m-body">
        <ListState query={dash} empty={false} text="" />
        {dash.data && <ReturnBanner data={dash.data} lang={lang} />}
        {dash.data && (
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
        <nav className="br-m-tiles" aria-label={t('tiles')}>
          {can('br.store.issue') && (
            <Link to="/m/out" className="br-m-tile green">
              <span className="i">
                <MIcon name="out" size={24} />
              </span>
              <b>{t('out.title')}</b>
            </Link>
          )}
          <Link to="/m/stock" className="br-m-tile violet">
            <span className="i">
              <MIcon name="scan" size={24} />
            </span>
            <b>{t('scanStock')}</b>
          </Link>
        </nav>
        {can('br.store.receive') && <ReturnRequests />}
        <h2>{t('approve.waiting')}</h2>
        <WaitingList limit={10} />
      </div>
    </>
  );
}

export function Stat({ value, label, tone }: { value: string; label: string; tone: string }) {
  return (
    <div className={tone}>
      <b>{value}</b>
      <small>{label}</small>
    </div>
  );
}
