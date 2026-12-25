import { Button, Checkbox, Drawer, Select } from 'antd';
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { useTranslation } from 'react-i18next';
import { useDashboard } from '@/api/brDash';
import { useMyScope } from '@/api/brScope';
import { useMe } from '@/api/me';
import { errorText } from '@/api/errors';
import { useCan } from '@/auth/useCan';
import { formatNumber } from '../br-common/format';
import { LoadingState } from '@/components/states';
import {
  AdminCard,
  DeadStockCard,
  KpiCard,
  PendingCard,
  PoolCard,
  ReorderCard,
  ReturnBanner,
  ReturnsCard,
  StoresCard,
  Tiles,
  TopUsedCard,
  TrendCard,
  ValueCard,
} from './cards';
import type { Tile } from './cards';
import { BR_DASH_NS, registerBrDashStrings } from './i18n';
import './br-dash.css';

registerBrDashStrings();

const STORE_TILES: Tile[] = [
  { key: 'out', to: '/br/out', icon: 'issue', permission: 'br.store.issue' },
  { key: 'in', to: '/br/in', icon: 'stock', permission: 'br.store.receive' },
  {
    key: 'req',
    to: '/br/requisitions',
    icon: 'requisition',
    permission: 'workflow.requisition.create',
  },
  { key: 'returns', to: '/br/returns', icon: 'issue', permission: 'br.store.receive' },
  { key: 'damage', to: '/br/returns?tab=damage', icon: 'item', permission: 'br.store.damage' },
  { key: 'transfer', to: '/br/transfer', icon: 'warehouse', permission: 'br.transfer.request' },
  { key: 'stock', to: '/br/stock', icon: 'item', permission: 'br.stock.view' },
  { key: 'reports', to: '/br/reports', icon: 'reports', permission: 'br.reports.view' },
  { key: 'monthly', to: '/br/monthly', icon: 'reports', permission: 'br.reports.view' },
];
const ADMIN_TILES: Tile[] = [
  { key: 'org', to: '/br/org', icon: 'warehouse', permission: 'br.org.manage' },
  { key: 'users', to: '/br/users', icon: 'users', permission: 'br.hrm.manage' },
  { key: 'items', to: '/br/items', icon: 'item', permission: 'br.items.manage' },
  { key: 'settings', to: '/br/settings/store', icon: 'settings', permission: 'br.settings.manage' },
];
const MONITORING = ['HQ', 'DEN', 'SUBDIV'];
const KNOWN = ['HQ', 'DEN', 'SUBDIV', 'INCHARGE', 'KEEPER', 'ADMIN']; // a requester (MOBILE) has no dashboard here

/** The dashboard of the signed-in person's role (docs/mockup/theme.html#dash). The server picks the numbers; this page
 *  only lays them out. Monitoring roles can narrow the stores with the "Showing data of" picker. */
export default function DashboardPage() {
  const { t, i18n } = useTranslation(BR_DASH_NS);
  const lang = i18n.language === 'bn' ? 'bn' : 'en';
  const scope = useMyScope();
  const me = useMe();
  const can = useCan();
  const [picked, setPicked] = useState<string[]>([]);
  const [draft, setDraft] = useState<string[]>([]);
  const [open, setOpen] = useState(false);
  const [chosen, setChosen] = useState<string | undefined>();
  const kinds = scope.data?.dashboard_types ?? [];
  const type =
    chosen && kinds.includes(chosen) ? chosen : (scope.data?.dashboard_type ?? undefined);
  const navigate = useNavigate();
  const dash = useDashboard(type, picked);
  if (scope.isLoading) return <LoadingState />;
  if (!type || !KNOWN.includes(type)) {
    return (
      <div className="br-page">
        <h1>{t('title')}</h1>
        <p>{t('none')}</p>
      </div>
    );
  }
  const data = dash.data;
  const store = type === 'INCHARGE' || type === 'KEEPER';
  const person = scope.data?.person;
  const name = (lang === 'bn' ? person?.name_bn : person?.name_en) || me.data?.display_name || '';
  const stores = scope.data?.offices ?? [];
  return (
    <div className="br-page br-dash">
      <h1>{t('greeting', { name })}</h1>
      <p>{t(`sub.${type}`)}</p>
      {kinds.length > 1 && (
        <Select
          aria-label={t('switch')}
          value={type}
          style={{ minWidth: 220 }}
          onChange={(v) => {
            setChosen(v);
            setPicked([]);
          }}
          options={kinds.map((k) => ({ value: k, label: t(`sub.${k}`) }))}
        />
      )}
      {MONITORING.includes(type) ? (
        <>
          <Button
            onClick={() => {
              setDraft(picked);
              setOpen(true);
            }}
          >
            {t('scope.button', { n: formatNumber(data?.offices.length ?? stores.length, lang) })}
          </Button>
          {can('br.map.view') && (
            <Button
              href="/br/map"
              onClick={(e) => {
                e.preventDefault();
                void navigate('/br/map');
              }}
            >
              {t('viewOnMap')}
            </Button>
          )}
          <Button onClick={() => window.print()}>{t('print')}</Button>
          <Drawer
            open={open}
            title={t('scope.title')}
            onClose={() => setOpen(false)}
            closeIcon={<span>{t('scope.close')}</span>}
          >
            <p>{t('scope.hint')}</p>
            <Checkbox.Group
              value={draft}
              onChange={(v) => setDraft(v as string[])}
              style={{ display: 'flex', flexDirection: 'column', gap: 6 }}
              options={stores.map((s) => ({
                value: s.key,
                label: lang === 'bn' ? s.name_bn : s.name_en,
              }))}
            />
            <div className="br-actions">
              <Button
                type="primary"
                onClick={() => {
                  setPicked(draft);
                  setOpen(false);
                }}
              >
                {t('scope.apply')}
              </Button>
              <Button
                onClick={() => {
                  setDraft([]);
                  setPicked([]);
                  setOpen(false);
                }}
              >
                {t('scope.all')}
              </Button>
            </div>
          </Drawer>
        </>
      ) : null}
      {dash.isError ? (
        <p role="alert">{errorText(dash.error) || t('error')}</p>
      ) : !data ? (
        <p role="status">{t('loading')}</p>
      ) : (
        <>
          {store ? <ReturnBanner data={data} lang={lang} /> : null}
          {type === 'ADMIN' ? (
            <>
              <AdminCard data={data} lang={lang} />
              <Tiles tiles={ADMIN_TILES} can={can} />
            </>
          ) : null}
          {data.kpis && type !== 'ADMIN' ? (
            <div className="br-dash-kpis">
              {data.kpis.map((k) => (
                <KpiCard key={k.key} kpi={k} lang={lang} />
              ))}
            </div>
          ) : null}
          {store ? <Tiles tiles={STORE_TILES} can={can} /> : null}
          <div className="br-dash-grid">
            {data.trend ? (
              <div className="span2">
                <TrendCard data={data} lang={lang} />
              </div>
            ) : null}
            {data.by_pool ? <PoolCard data={data} lang={lang} /> : null}
          </div>
          {data.by_zone || data.by_den ? (
            <div className="br-dash-grid">
              {data.by_zone ? (
                <ValueCard title={t('zone.title')} rows={data.by_zone} lang={lang} />
              ) : null}
              {data.by_den ? (
                <ValueCard title={t('zone.den')} rows={data.by_den} lang={lang} />
              ) : null}
            </div>
          ) : null}
          <div className="br-dash-grid">
            <PendingCard data={data} lang={lang} />
            {data.top_used ? <TopUsedCard data={data} lang={lang} /> : null}
            <ReorderCard data={data} lang={lang} />
          </div>
          {data.stores || data.returns || data.returns_by_den ? (
            <div className="br-dash-grid">
              {data.stores ? (
                <div className="span2">
                  <StoresCard data={data} lang={lang} />
                </div>
              ) : null}
              {!store ? <ReturnsCard data={data} lang={lang} /> : null}
            </div>
          ) : null}
          {data.dead_stock ? <DeadStockCard data={data} lang={lang} /> : null}
        </>
      )}
    </div>
  );
}
