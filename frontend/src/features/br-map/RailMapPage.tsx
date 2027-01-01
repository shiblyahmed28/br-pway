import { Button, Checkbox, Input } from 'antd';
import type { Map as MlMap, MapMouseEvent } from 'maplibre-gl';
import * as maplibregl from 'maplibre-gl';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useMapConfig, useMapLayer } from '@/api/brMap';
import { useCan } from '@/auth/useCan';
import type { DetailKind, LabelZoom, MapCollection } from '@/api/brMap';
import { BR_TOKENS } from '@/theme/br';
import EditDrawer from './EditDrawer';
import type { EditTarget } from './EditDrawer';
import InfoPanel from './InfoPanel';
import MapView from './MapView';
import { BD_BOUNDS } from './style/baseStyle';
import { BR_MAP_NS, registerBrMapStrings } from './i18n';
import {
  GAUGE_COLOR,
  OFFICE_COLOR,
  officeColor,
  ZONE_COLOR,
  OFFICE_SHAPE,
  labelVisible,
  name,
  searchFeatures,
  text,
  withJurisdictionColors,
} from './mapLogic';
import './br-map.css';

registerBrMapStrings();

type LayerKey = 'lines' | 'stations' | 'labels' | 'ssae' | 'aen' | 'den' | 'places' | 'juris';
const DEFAULT_LAYERS: Record<LayerKey, boolean> = {
  lines: true,
  stations: true,
  labels: true,
  ssae: true,
  aen: true,
  den: true,
  places: true,
  juris: false,
};
const LEVEL_GROUP: Record<string, LayerKey> = {
  SSAEWAY: 'ssae',
  SUBDIV: 'aen',
  DIV: 'den',
  ZONE: 'den',
  HQ: 'den',
};

const SHAPES: Record<string, string> = {
  star: '<svg width="22" height="22" viewBox="0 0 24 24"><path d="M12 2l3 7 7 .8-5.3 4.8 1.6 7.4L12 18l-6.3 4 1.6-7.4L2 9.8 9 9z" fill="currentColor" stroke="white" stroke-width="1.4"/></svg>',
  square:
    '<svg width="16" height="16" viewBox="0 0 16 16"><rect x="1" y="1" width="14" height="14" rx="3" fill="currentColor" stroke="white" stroke-width="1.6"/></svg>',
  diamond:
    '<svg width="18" height="18" viewBox="0 0 18 18"><rect x="3.5" y="3.5" width="11" height="11" transform="rotate(45 9 9)" fill="currentColor" stroke="white" stroke-width="1.6"/></svg>',
  pin: '<svg width="20" height="26" viewBox="0 0 20 26"><path d="M10 25s8-8.5 8-14.5a8 8 0 10-16 0C2 16.5 10 25 10 25z" fill="currentColor" stroke="white" stroke-width="1.6"/><circle cx="10" cy="10.5" r="3.2" fill="white"/></svg>',
};

interface MarkerRec {
  marker: maplibregl.Marker;
  el: HTMLElement;
  type?: string;
  group: LayerKey;
}
/** Shows or hides the DOM markers for the layer switches and the zoom (outside the component: it edits elements). */
function applyVisibility(
  list: MarkerRec[],
  zoom: number,
  layers: Record<LayerKey, boolean>,
  z: LabelZoom,
): void {
  for (const m of list) {
    const show =
      m.group === 'labels'
        ? layers.labels && layers.stations && labelVisible(m.type ?? '', zoom, z)
        : layers[m.group];
    m.el.style.display = show ? '' : 'none';
  }
}

interface Sel {
  kind: DetailKind;
  id: string;
}

/** The rail map (theme.html#map): lines by gauge or by store, stations with labels by zoom, offices, places, search
 *  and an info panel with the people responsible. Every number comes from the layer API; scope is the server's. */
export default function RailMapPage() {
  const { t, i18n } = useTranslation(BR_MAP_NS);
  const lang = i18n.language;
  const lines = useMapLayer('lines');
  const segments = useMapLayer('segments');
  const can = useCan();
  const [showHidden, setShowHidden] = useState(false);
  const stations = useMapLayer('stations', showHidden && can('br.map.edit'));
  const offices = useMapLayer('offices');
  const places = useMapLayer('places', showHidden && can('br.map.edit'));
  const config = useMapConfig();
  const [map, setMap] = useState<MlMap | null>(null);
  const [layers, setLayers] = useState(DEFAULT_LAYERS);
  const [sel, setSel] = useState<Sel | null>(null);
  const [query, setQuery] = useState('');
  const [goal, setGoal] = useState<[number, number] | null>(null);
  const [adding, setAdding] = useState(false);
  const addingRef = useRef(false); // read by map click handlers, which are bound once
  useEffect(() => {
    addingRef.current = adding;
  }, [adding]);
  const [edit, setEdit] = useState<EditTarget | null>(null);
  const markers = useRef<MarkerRec[]>([]);

  const hits = useMemo(
    () => searchFeatures(stations.data?.features ?? [], offices.data?.features ?? [], query, lang),
    [stations.data, offices.data, query, lang],
  );

  // sources and layers: added once the map and the data are there; data is replaced when it changes
  useEffect(() => {
    if (!map || !segments.data || !stations.data || !places.data) return;
    const set = (id: string, data: MapCollection) => {
      const src = map.getSource(id) as maplibregl.GeoJSONSource | undefined;
      if (src) src.setData(data as never);
      else map.addSource(id, { type: 'geojson', data: data as never });
    };
    set('segments', withJurisdictionColors(segments.data));
    set('stations', stations.data);
    set('places', places.data);
    if (map.getLayer('seg-case')) return;
    const gauge: unknown[] = ['match', ['get', 'gauge']];
    for (const [k, c] of Object.entries(GAUGE_COLOR)) gauge.push(k, c);
    gauge.push(BR_TOKENS.mut);
    map.addLayer({
      id: 'seg-case',
      type: 'line',
      source: 'segments',
      paint: {
        'line-color': BR_TOKENS.white,
        'line-width': ['interpolate', ['linear'], ['zoom'], 5, 3, 12, 9],
      },
      layout: { 'line-cap': 'round' },
    });
    map.addLayer({
      id: 'seg-line',
      type: 'line',
      source: 'segments',
      paint: {
        'line-color': gauge as never,
        'line-width': ['interpolate', ['linear'], ['zoom'], 5, 1.6, 12, 5],
      },
      layout: { 'line-cap': 'round' },
    });
    map.addLayer({
      id: 'seg-double',
      type: 'line',
      source: 'segments',
      filter: ['==', ['get', 'track'], 'D'],
      paint: {
        'line-color': BR_TOKENS.white,
        'line-width': ['interpolate', ['linear'], ['zoom'], 5, 0.5, 12, 1.4],
        'line-dasharray': [2, 2],
      },
    });
    map.addLayer({
      id: 'seg-selected',
      type: 'line',
      source: 'segments',
      filter: ['==', ['get', 'id'], ''],
      paint: { 'line-color': BR_TOKENS.mut, 'line-opacity': 0.55, 'line-width': 12 },
    });
    map.addLayer({
      id: 'seg-hit',
      type: 'line',
      source: 'segments',
      paint: { 'line-color': BR_TOKENS.white, 'line-opacity': 0, 'line-width': 14 },
    });
    map.addLayer({
      id: 'st-circle',
      type: 'circle',
      source: 'stations',
      paint: {
        'circle-radius': ['match', ['get', 'type'], ['JUNCTION', 'TERMINAL'], 5.5, 3.6],
        'circle-opacity': ['case', ['==', ['get', 'active'], false], 0.35, 1],
        'circle-color': BR_TOKENS.white,
        'circle-stroke-width': ['match', ['get', 'type'], ['JUNCTION', 'TERMINAL'], 2.4, 1.6],
        'circle-stroke-color': [
          'match',
          ['get', 'type'],
          ['JUNCTION', 'TERMINAL'],
          BR_TOKENS.red,
          BR_TOKENS.ink,
        ],
      },
    });
    map.addLayer({
      id: 'places',
      type: 'circle',
      source: 'places',
      // thousands come from OpenStreetMap: shown when zoomed in, places entered by hand always
      filter: ['any', ['!=', ['get', 'source'], 'OSM'], ['>=', ['zoom'], 10]],
      paint: {
        'circle-radius': 4,
        'circle-opacity': ['case', ['==', ['get', 'active'], false], 0.35, 1],
        'circle-color': BR_TOKENS.yel,
        'circle-stroke-color': BR_TOKENS.white,
        'circle-stroke-width': 1.5,
      },
    });
    const pick = (layer: string, kind: DetailKind, prop: string) => {
      map.on(
        'click',
        layer,
        (e: MapMouseEvent & { features?: { properties: Record<string, unknown> }[] }) => {
          const p = e.features?.[0]?.properties;
          if (p && !addingRef.current) setSel({ kind, id: text(p[prop]) });
        },
      );
      map.on('mouseenter', layer, () => (map.getCanvas().style.cursor = 'pointer'));
      map.on('mouseleave', layer, () => (map.getCanvas().style.cursor = ''));
    };
    pick('st-circle', 'stations', 'code');
    pick('places', 'places', 'id');
    map.on(
      'click',
      'seg-hit',
      (e: MapMouseEvent & { features?: { properties: Record<string, unknown> }[] }) => {
        // a station dot on top wins over the track under it
        if (map.queryRenderedFeatures(e.point, { layers: ['st-circle', 'places'] }).length) return;
        const p = e.features?.[0]?.properties;
        if (p && !addingRef.current) setSel({ kind: 'segments', id: text(p.id) });
      },
    );
    map.on('mouseenter', 'seg-hit', () => (map.getCanvas().style.cursor = 'pointer'));
    map.on('mouseleave', 'seg-hit', () => (map.getCanvas().style.cursor = ''));
  }, [map, segments.data, stations.data, places.data, setSel]);

  // DOM markers: offices (no glyph files are needed) and station names
  useEffect(() => {
    if (!map || !offices.data || !stations.data) return;
    markers.current.forEach((m) => m.marker.remove());
    markers.current = [];
    // offices on one point (DEN1 to DEN3 at Dhaka) fan out sideways so none covers another
    const here = new Map<string, number>();
    const total = new Map<string, number>();
    const at = (f: MapCollection['features'][number]) =>
      f.geometry.type === 'Point' ? f.geometry.coordinates.join(',') : '';
    for (const f of offices.data.features) total.set(at(f), (total.get(at(f)) ?? 0) + 1);
    for (const f of offices.data.features) {
      if (f.geometry.type !== 'Point') continue;
      const level = text(f.properties.level);
      const nth = here.get(at(f)) ?? 0;
      here.set(at(f), nth + 1);
      const spread = (nth - ((total.get(at(f)) ?? 1) - 1) / 2) * 20;
      const el = document.createElement('button');
      el.type = 'button';
      el.className = `br-map-office ${f.properties.in_scope ? 'in' : 'out'}`;
      el.style.color = officeColor(level, text(f.properties.zone));
      el.innerHTML = SHAPES[OFFICE_SHAPE[level] ?? 'square'] ?? '';
      el.title = name(f.properties, lang);
      el.addEventListener('click', (ev) => {
        ev.stopPropagation();
        setSel({ kind: 'offices', id: text(f.properties.id) });
      });
      const marker = new maplibregl.Marker({
        element: el,
        anchor: level === 'SSAEWAY' ? 'bottom' : 'center',
        offset: [spread, 0],
      })
        .setLngLat(f.geometry.coordinates)
        .addTo(map);
      markers.current.push({ marker, el, group: LEVEL_GROUP[level] ?? 'den' });
    }
    for (const f of stations.data.features) {
      if (f.geometry.type !== 'Point') continue;
      const el = document.createElement('span');
      el.className = 'br-map-label';
      el.textContent = name(f.properties, lang);
      const marker = new maplibregl.Marker({ element: el, anchor: 'left', offset: [9, 0] })
        .setLngLat(f.geometry.coordinates)
        .addTo(map);
      markers.current.push({ marker, el, type: text(f.properties.type), group: 'labels' });
    }
    return () => {
      markers.current.forEach((m) => m.marker.remove());
      markers.current = [];
    };
  }, [map, offices.data, stations.data, lang, setSel]);

  // `br.map.default_view`: "bangladesh" fits the country (the map's own start); "lon,lat,zoom" opens there instead
  const startView = config.data?.default_view;
  useEffect(() => {
    if (!map || !startView) return;
    const parts = startView.split(',').map((x) => Number(x.trim()));
    if (parts.length === 3 && parts.every((n) => Number.isFinite(n))) {
      map.jumpTo({ center: [parts[0] as number, parts[1] as number], zoom: parts[2] as number });
    }
  }, [map, startView]);

  // the place chosen in the search; a map that is still loading goes there as soon as it can
  useEffect(() => {
    if (map && goal) map.flyTo({ center: goal, zoom: Math.max(map.getZoom(), 9) });
  }, [map, goal]);

  const zoomLevels = useMemo(
    () => config.data?.label_min_zoom ?? { major: 6, junction: 8, all: 10 },
    [config.data],
  );
  const syncVisibility = useCallback(() => {
    if (!map) return;
    applyVisibility(markers.current, map.getZoom(), layers, zoomLevels);
  }, [map, layers, zoomLevels]);
  useEffect(() => {
    if (!map) return;
    syncVisibility();
    map.on('zoom', syncVisibility);
    return () => void map.off('zoom', syncVisibility);
  }, [map, syncVisibility, offices.data, stations.data, lang]);

  // layer toggles, jurisdiction colouring and the selected track
  useEffect(() => {
    if (!map || !map.getLayer('seg-line')) return;
    const vis = (id: string, on: boolean) =>
      map.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none');
    for (const id of ['seg-case', 'seg-line', 'seg-double', 'seg-hit']) vis(id, layers.lines);
    vis('st-circle', layers.stations);
    vis('places', layers.places);
    const gauge: unknown[] = ['match', ['get', 'gauge']];
    for (const [k, c] of Object.entries(GAUGE_COLOR)) gauge.push(k, c);
    gauge.push(BR_TOKENS.mut);
    map.setPaintProperty(
      'seg-line',
      'line-color',
      layers.juris ? ['get', 'jcolor'] : (gauge as never),
    );
  }, [map, layers, segments.data, stations.data]);
  useEffect(() => {
    if (!map || !map.getLayer('seg-selected')) return;
    map.setFilter('seg-selected', ['==', ['get', 'id'], sel?.kind === 'segments' ? sel.id : '']);
  }, [map, sel, segments.data]);

  // "Add place": the next click on the map sets the point and opens the form
  useEffect(() => {
    if (!map || !adding) return;
    map.getCanvas().style.cursor = 'crosshair';
    const onClick = (e: MapMouseEvent) => {
      setAdding(false);
      setEdit({ mode: 'create', lat: e.lngLat.lat, lon: e.lngLat.lng });
    };
    map.once('click', onClick);
    return () => {
      map.off('click', onClick);
      map.getCanvas().style.cursor = '';
    };
  }, [map, adding]);

  const open = (hit: (typeof hits)[number]) => {
    setGoal([hit.lon, hit.lat]);
    setSel({ kind: hit.kind, id: hit.id });
    setQuery('');
  };
  const toggle = (k: LayerKey) => setLayers((s) => ({ ...s, [k]: !s[k] }));
  const layerRows: [LayerKey, string][] = [
    ['lines', 'layers.lines'],
    ['stations', 'layers.stations'],
    ['labels', 'layers.labels'],
    ['ssae', 'layers.ssae'],
    ['aen', 'layers.aen'],
    ['den', 'layers.den'],
    ['places', 'layers.places'],
    ['juris', 'layers.juris'],
  ];
  const failed = [lines, segments, stations, offices, places].some((q) => q.isError);

  return (
    <div className="br-map-page">
      <h1 className="br-map-title">{t('title')}</h1>
      <p className="br-map-sub">{t('sub')}</p>
      {can('br.map.edit') && (
        <Button onClick={() => setAdding(true)} disabled={adding} style={{ marginBottom: 8 }}>
          {adding ? t('edit.clickMap') : t('edit.addPlace')}
        </Button>
      )}
      {failed && <div role="alert">{t('loadFailed')}</div>}
      <div className="br-map-wrap">
        <MapView height="100%" onReady={setMap} />
        <div className="br-map-panel br-map-search">
          <Input
            allowClear
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onPressEnter={() => hits[0] && open(hits[0])}
            placeholder={t('search.placeholder')}
            aria-label={t('search.label')}
          />
          {query.trim() !== '' && (
            <ul className="br-map-results" aria-label={t('search.results')}>
              {hits.length === 0 && <li className="muted">{t('search.none')}</li>}
              {hits.map((h) => (
                <li key={`${h.kind}-${h.id}`}>
                  <button type="button" onClick={() => open(h)}>
                    {h.label} <span className="br-map-tag">{h.code}</span>{' '}
                    <small>
                      {t(
                        h.kind === 'stations'
                          ? 'kind.station'
                          : h.level
                            ? `level.${h.level}`
                            : 'kind.office',
                      )}
                    </small>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="br-map-panel br-map-side">
          <div className="br-map-layers">
            <h4>{t('layers.title')}</h4>
            {layerRows.map(([k, label]) => (
              <Checkbox
                key={k}
                checked={layers[k]}
                onChange={() => toggle(k)}
                style={{ display: 'flex', marginInlineStart: 0 }}
              >
                {t(label)}
              </Checkbox>
            ))}
            {can('br.map.edit') && (
              <Checkbox
                checked={showHidden}
                onChange={() => setShowHidden((v) => !v)}
                style={{ display: 'flex', marginInlineStart: 0 }}
              >
                {t('layers.hidden')}
              </Checkbox>
            )}
          </div>
          <div className="br-map-legend">
            {Object.entries(GAUGE_COLOR).map(([g, c]) => (
              <span key={g}>
                <i style={{ background: c }} />
                {t(`legend.${g}`)}
              </span>
            ))}
            <span>
              <i className="dash" />
              {t('legend.double')}
            </span>
            {Object.keys(OFFICE_SHAPE).flatMap((level) =>
              (level === 'SSAEWAY' ? Object.keys(ZONE_COLOR) : ['']).map((zone) => (
                <span
                  key={`${level}${zone}`}
                  className="br-map-legend-office"
                  style={{ color: officeColor(level, zone) || OFFICE_COLOR[level] }}
                >
                  <b
                    aria-hidden
                    dangerouslySetInnerHTML={{
                      __html: SHAPES[OFFICE_SHAPE[level] ?? 'square'] ?? '',
                    }}
                  />
                  <em>
                    {zone ? `${t(`level.${level}`)} · ${t(`zone.${zone}`)}` : t(`level.${level}`)}
                  </em>
                </span>
              )),
            )}
            <Button size="small" onClick={() => map?.fitBounds(BD_BOUNDS, { padding: 8 })}>
              {t('fit')}
            </Button>
          </div>
        </div>
        {sel && (
          <InfoPanel
            kind={sel.kind}
            id={sel.id}
            onClose={() => setSel(null)}
            onEdit={(detail) => {
              if (detail.kind === 'station' || detail.kind === 'segment' || detail.kind === 'place')
                setEdit({
                  mode: 'edit',
                  kind: `${detail.kind}s` as 'stations' | 'segments' | 'places',
                  id: sel.id,
                  detail,
                });
            }}
          />
        )}
        {edit && (
          <EditDrawer
            target={edit}
            onClose={() => setEdit(null)}
            onSaved={(kind, id) => {
              setEdit(null);
              setSel({ kind, id });
            }}
          />
        )}
      </div>
    </div>
  );
}
