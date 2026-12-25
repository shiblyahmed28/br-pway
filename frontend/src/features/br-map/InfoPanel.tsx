import { Alert, Button } from 'antd';
import { AttachmentList } from '@/components/AttachmentList';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { useMapDetail } from '@/api/brMap';
import type { DetailKind, MapDetail, MapPerson } from '@/api/brMap';
import { useCan } from '@/auth/useCan';
import { formatNumber } from '../br-common/format';
import { OFFICE_COLOR, name } from './mapLogic';
import { BR_MAP_NS } from './i18n';

const KIND_COLOR: Record<string, string> = {
  segment: 'var(--blue-600)',
  line: 'var(--blue-600)',
  station: 'var(--red-600)',
  place: 'var(--gold-600)',
};

function Person({ p, lang, profile }: { p: MapPerson; lang: string; profile: boolean }) {
  const { t } = useTranslation(BR_MAP_NS);
  const who = (lang === 'bn' ? p.name_bn : p.name_en) || p.name_en || p.name_bn;
  return (
    <div className="br-map-person">
      <div style={{ flex: 1 }}>
        <div className="pn">{who}</div>
        <div className="pr">
          {p.post}
          {p.mobile ? ` · ${p.mobile}` : ''}
        </div>
      </div>
      {p.mobile && (
        <a className="br-map-btn" href={`tel:${p.mobile}`} aria-label={`${t('info.call')} ${who}`}>
          {t('info.call')}
        </a>
      )}
      {profile && (
        <Link
          className="br-map-btn"
          to={`/br/users?q=${encodeURIComponent(p.name_en || p.name_bn)}`}
        >
          {t('info.profile')}
        </Link>
      )}
    </div>
  );
}

function Rows({ rows }: { rows: [string, string | number | null | undefined][] }) {
  return (
    <dl className="br-map-kv">
      {rows
        .filter(([, v]) => v !== null && v !== undefined && v !== '')
        .map(([k, v]) => (
          <div key={k} style={{ display: 'contents' }}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
    </dl>
  );
}

/** The popup of the map (docs/modules/br_map.md): track, station, line, place or office with the people responsible. */
const OWNER: Record<string, string> = {
  station: 'br_map.station',
  segment: 'br_map.segment',
  line: 'br_map.line',
  place: 'br_map.place',
};

export default function InfoPanel({
  kind,
  id,
  onClose,
  onEdit,
}: {
  kind: DetailKind;
  id: string;
  onClose: () => void;
  onEdit?: (detail: MapDetail) => void;
}) {
  const { t, i18n } = useTranslation(BR_MAP_NS);
  const lang = i18n.language;
  const can = useCan();
  const { data, isLoading, isError } = useMapDetail(kind, id);
  const num = (n: number | null | undefined, d = 0) =>
    n === null || n === undefined ? '' : formatNumber(n, lang, d);

  let title = '';
  let sub = t(`kind.${data?.kind ?? kind}`);
  let color = KIND_COLOR[data?.kind ?? ''] ?? 'var(--g-700)';
  let rows: [string, string | number | null | undefined][] = [];
  let people: MapPerson[] = [];
  let gangs: (string | number)[] = [];
  if (data) {
    const line = typeof data.line === 'object' ? data.line : undefined;
    if (data.kind === 'segment' && line) {
      title = `${name(line as unknown as Record<string, unknown>, lang)} · ${data.from_station} – ${data.to_station}`;
      rows = [
        [t('info.gauge'), data.gauge ? t(`gauge.${data.gauge}`) : ''],
        [t('info.track'), data.track ? t(`track.${data.track}`) : ''],
        [t('info.traction'), data.traction],
        [t('info.mps'), data.mps_kmh ? `${num(data.mps_kmh)} ${t('info.kmh')}` : ''],
        [
          t('info.length'),
          data.length_km !== undefined ? `${num(data.length_km, 1)} ${t('info.km')}` : '',
        ],
        [t('info.chainage'), `${num(data.km_from, 1)} – ${num(data.km_to, 1)} ${t('info.km')}`],
        [t('info.stations'), data.stations?.join(' → ')],
      ];
    } else {
      title = name(data as unknown as Record<string, unknown>, lang);
      if (data.kind === 'station')
        rows = [
          [t('info.code'), data.code],
          [t('info.type'), data.type ? t(`stationType.${data.type}`) : ''],
          [t('info.platforms'), num(data.platforms)],
          [
            t('info.elevation'),
            data.elevation_m != null ? `${num(data.elevation_m, 1)} ${t('info.m')}` : '',
          ],
          [t('info.zone'), data.zone],
          [t('info.position'), `${num(Number(data.lat), 5)}, ${num(Number(data.lon), 5)}`],
          [t('info.lines'), data.lines?.join(', ')],
        ];
      if (data.kind === 'place')
        rows = [
          [t('info.type'), data.place_kind ? t(`placeKind.${data.place_kind}`) : ''],
          [t('info.line'), typeof data.line === 'string' ? data.line : ''],
          [t('info.chainage'), data.km != null ? `${num(data.km, 1)} ${t('info.km')}` : ''],
          [t('info.source'), data.source === 'OSM' ? t('info.sourceOsm') : ''],
        ];
      if (data.kind === 'office') {
        sub = t(`level.${data.level}`, { defaultValue: data.level });
        color = OFFICE_COLOR[data.level ?? ''] ?? color;
        rows = [
          [t('info.code'), data.code],
          [t('info.phone'), data.phone],
          [t('info.email'), data.email],
        ];
        if (data.kpi)
          rows.push(
            [t('info.value'), `৳ ${num(data.kpi.value)}`],
            [t('info.items'), num(data.kpi.items)],
            [t('info.below'), num(data.kpi.below_reorder)],
            [
              t('info.return'),
              data.kpi.return_status
                ? t(`returnStatus.${data.kpi.return_status}`, {
                    defaultValue: data.kpi.return_status,
                  })
                : t('info.noReturn'),
            ],
          );
      }
      if (data.kind === 'line')
        rows = [
          [t('info.code'), data.code],
          [t('info.gauge'), data.gauge ? t(`gauge.${data.gauge}`) : ''],
          [t('info.track'), data.track ? t(`track.${data.track}`) : ''],
          [t('info.mps'), data.mps_kmh ? `${num(data.mps_kmh)} ${t('info.kmh')}` : ''],
        ];
    }
    if (data.kind === 'station' || data.kind === 'place' || data.kind === 'line') {
      const text =
        lang === 'bn' ? data.details_bn || data.details_en : data.details_en || data.details_bn;
      rows = [...rows, [t('info.address'), data.address], [t('info.details'), text]];
    }
    people = data.holders ?? data.responsible?.chain.flatMap((c) => c.holders) ?? [];
    gangs = data.gangs ?? data.responsible?.gangs ?? [];
  }

  return (
    <aside className="br-map-panel br-map-info" aria-label={t('info.title')}>
      <div className="ih" style={{ background: color }}>
        <div>
          <div className="small">{sub}</div>
          <div className="title">{title || t('loading')}</div>
        </div>
        <button type="button" className="close" onClick={onClose} aria-label={t('info.close')}>
          ×
        </button>
      </div>
      <div className="ib">
        {isLoading && <div>{t('loading')}</div>}
        {isError && <Alert type="warning" showIcon message={t('info.notFound')} />}
        {data && (
          <>
            <Rows rows={rows} />
            {data.kind === 'office' && !data.in_scope && (
              <p className="br-map-note">{t('info.outOfScope')}</p>
            )}
            {(data.responsible || data.holders) && (
              <h5>{data.kind === 'office' ? t('info.people') : t('info.responsible')}</h5>
            )}
            {data.responsible?.chain.map((c) => (
              <div key={c.office}>
                <div className="br-map-office-name">
                  {t(`level.${c.level}`, { defaultValue: c.level })} ·{' '}
                  {name(c as unknown as Record<string, unknown>, lang)}
                </div>
                {c.holders.map((p) => (
                  <Person
                    key={`${c.office}${p.role}${p.user_id ?? p.name_en}`}
                    p={p}
                    lang={lang}
                    profile={can('br.hrm.manage')}
                  />
                ))}
              </div>
            ))}
            {data.holders?.map((p) => (
              <Person
                key={`${p.role}${p.user_id ?? p.name_en}`}
                p={p}
                lang={lang}
                profile={can('br.hrm.manage')}
              />
            ))}
            {people.length === 0 && (data.responsible || data.holders) && (
              <p className="br-map-note">{t('info.noPeople')}</p>
            )}
            {gangs.length > 0 && <Rows rows={[[t('info.gangs'), gangs.join(', ')]]} />}
            {OWNER[data.kind] && <AttachmentList ownerType={OWNER[data.kind]!} ownerId={data.id} />}
            {can('br.map.edit') && data.kind !== 'office' && data.kind !== 'line' && (
              <Button style={{ marginTop: 8 }} onClick={() => onEdit?.(data)}>
                {t('info.edit')}
              </Button>
            )}
          </>
        )}
      </div>
    </aside>
  );
}
