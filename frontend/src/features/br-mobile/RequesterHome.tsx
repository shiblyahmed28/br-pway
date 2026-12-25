import { Link } from 'react-router';
import { useBellCount } from '@/api/brComms';
import { useMobileHome } from '@/api/brMobile';
import { MIcon } from './MIcon';
import type { MIconName } from './MIcon';
import { Chip, Head, ListState } from './parts';
import { useWords } from './words';

/** Screen 2: what is ready comes first, then four big tiles and the person's stretch of line. */
export default function RequesterHome() {
  const { t, pick, digits, km } = useWords();
  const home = useMobileHome();
  const bell = useBellCount();
  const unread = bell.data?.unread ?? 0;
  const d = home.data;
  if (!d)
    return (
      <>
        <Head title={t('appName')} />
        <div className="br-m-body">
          <ListState query={home} empty={false} text="" />
        </div>
      </>
    );
  const name = pick(d.person?.name_bn, d.person?.name_en);
  const tiles: { to: string; icon: MIconName; tone: string; title: string; sub: string }[] = [
    { to: '/m/new', icon: 'plus', tone: 'orange', title: t('tile.new'), sub: t('tile.newSub') },
    {
      to: '/m/requests',
      icon: 'req',
      tone: 'blue',
      title: t('tile.mine'),
      sub: t('tile.mineSub', { n: digits(d.active) }),
    },
    {
      to: '/m/return',
      icon: 'ret',
      tone: 'teal',
      title: t('tile.return'),
      sub: t('tile.returnSub'),
    },
    {
      to: '/m/stock',
      icon: 'box',
      tone: 'violet',
      title: t('tile.stock'),
      sub: t('tile.stockSub'),
    },
  ];
  return (
    <>
      <Head
        title={name ? t('welcome', { name }) : t('appName')}
        sub={[
          pick(d.person?.designation_bn, d.person?.designation_en),
          d.gang && t('gang', { n: digits(d.gang.number) }),
          `SSAE/WAY ${pick(d.office.name_bn, d.office.name_en)}`,
        ]
          .filter(Boolean)
          .join(' · ')}
        lead={<span className="br-m-avatar">{[...name][0] ?? 'P'}</span>}
      >
        <Link to="/m/alerts" className="br-m-bell" aria-label={t('alertsN', { n: digits(unread) })}>
          <MIcon name="bell" size={22} />
          {unread > 0 && <span>{digits(unread > 99 ? '99+' : unread)}</span>}
        </Link>
      </Head>
      <div className="br-m-body">
        {d.ready.map((r) => (
          <Link key={r.id} to={`/m/requests/${r.id}`} className="br-m-card br-m-ready">
            <span className="row">
              <b>{t('readyTitle')}</b>
              <Chip tone="green">{t('status.ready')}</Chip>
            </span>
            <small>
              {digits(r.number)} · {pick(r.items_bn.join(', '), r.items_en.join(', '))}
              {' — '}
              {t('collectNow')}
            </small>
          </Link>
        ))}
        <nav className="br-m-tiles" aria-label={t('tiles')}>
          {tiles.map((x) => (
            <Link key={x.to} to={x.to} className={`br-m-tile ${x.tone}`}>
              <span className="i">
                <MIcon name={x.icon} size={24} />
              </span>
              <b>{x.title}</b>
              <small>{x.sub}</small>
            </Link>
          ))}
        </nav>
        {d.gang && (
          <div className="br-m-card">
            <small>{t('area')}</small>
            <b>
              {pick(d.gang.section_bn, d.gang.section_en)}
              {km(d.gang.km_from, d.gang.km_to) &&
                ` · ${t('kmRange', { km: km(d.gang.km_from, d.gang.km_to) })}`}
            </b>
            <small>
              {t('team', {
                mates: digits(d.gang.mates),
                keymen: digits(d.gang.keymen),
                waymen: digits(d.gang.waymen),
              })}
            </small>
          </div>
        )}
      </div>
    </>
  );
}
