import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from './client';

/** GET /br/map/... (docs/API.md, 8.1 and 8.3). Layers are GeoJSON FeatureCollections. */
export type MapKind = 'lines' | 'segments' | 'stations' | 'offices' | 'places';
export type DetailKind = 'stations' | 'segments' | 'lines' | 'places' | 'offices';

export interface MapFeature {
  type: 'Feature';
  geometry:
    | { type: 'Point'; coordinates: [number, number] }
    | { type: 'LineString'; coordinates: [number, number][] };
  properties: Record<string, unknown> & { id: string };
}
export interface MapCollection {
  type: 'FeatureCollection';
  features: MapFeature[];
}
export interface LabelZoom {
  major: number;
  junction: number;
  all: number;
}
export interface MapConfig {
  label_min_zoom: LabelZoom;
  default_view: string;
}
export interface MapPerson {
  post: string;
  role: string;
  name_bn: string;
  name_en: string;
  mobile?: string | null;
  email?: string | null;
  user_id?: string | null;
}
export interface MapResponsible {
  office: string;
  chain: {
    office: string;
    level: string;
    name_bn: string;
    name_en: string;
    holders: MapPerson[];
  }[];
  gangs: (string | number)[];
}
export interface MapKpi {
  value: number;
  items: number;
  below_reorder: number;
  out_of_stock: number;
  return_status: string;
}
/** The popup data of any kind; fields not used by a kind are absent. */
export interface MapDetail {
  kind: 'station' | 'segment' | 'line' | 'place' | 'office';
  id: string;
  code?: string;
  key?: string;
  name_bn?: string;
  name_en?: string;
  type?: string;
  level?: string;
  gauge?: string;
  track?: string;
  traction?: string;
  mps_kmh?: number | null;
  length_km?: number;
  km_from?: number;
  km_to?: number;
  platforms?: number | null;
  elevation_m?: number | null;
  zone?: string;
  lat?: number;
  lon?: number;
  phone?: string;
  email?: string;
  line?: string | { code: string; name_bn: string; name_en: string };
  lines?: string[];
  stations?: string[];
  from_station?: string;
  to_station?: string;
  place_kind?: string;
  source?: string;
  km?: number | null;
  in_scope?: boolean;
  kpi?: MapKpi;
  holders?: MapPerson[];
  gangs?: (string | number)[];
  responsible?: MapResponsible | null;
  attachments?: { id: string; name: string }[];
  address?: string;
  active?: boolean;
  details_bn?: string;
  details_en?: string;
  jurisdiction?: { km_from: number; km_to: number; office: string; auto: boolean }[];
  /** Stretches of the line (km) that no store looks after. */
  gaps?: { km_from: number; km_to: number }[];
}

/** Fields of a PATCH or a place POST (docs/API.md, 8.4); geometry is never sent. */
export type MapEditBody = Record<string, string | number | boolean | null>;
export interface JurisdictionRange {
  km_from: number | string;
  km_to: number | string;
  office: string;
}

/** `hidden` also lists hidden stations and places (only people with br.map.edit get them). */
export function useMapLayer(kind: MapKind, hidden = false) {
  return useQuery({
    queryKey: ['br-map', 'layer', kind, hidden],
    queryFn: () =>
      apiFetch<MapCollection>(`/api/v1/br/map/layers/${kind}.geojson${hidden ? '?hidden=1' : ''}`),
    staleTime: 60_000,
  });
}
export function useMapConfig() {
  return useQuery({
    queryKey: ['br-map', 'config'],
    queryFn: () => apiFetch<MapConfig>('/api/v1/br/map/config/'),
    staleTime: 5 * 60_000,
  });
}
export function useMapDetail(kind: DetailKind | null, id: string | null) {
  return useQuery({
    queryKey: ['br-map', 'detail', kind, id],
    queryFn: () => apiFetch<MapDetail>(`/api/v1/br/map/${kind}/${encodeURIComponent(id ?? '')}/`),
    enabled: kind !== null && id !== null,
  });
}

/** PATCH /br/map/{stations|lines|segments|places}/{id}/ (`br.map.edit`). */
export function usePatchMap() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (v: { kind: DetailKind; id: string; body: MapEditBody }) =>
      apiFetch<MapDetail>(`/api/v1/br/map/${v.kind}/${encodeURIComponent(v.id)}/`, {
        method: 'PATCH',
        body: v.body,
      }),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['br-map'] }),
  });
}
/** POST /br/map/places/: a point place put on the map. */
export function useCreatePlace() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: MapEditBody) =>
      apiFetch<MapDetail>('/api/v1/br/map/places/', { method: 'POST', body }),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['br-map'] }),
  });
}
/** PUT /br/map/lines/{code}/jurisdiction/: replaces the km ranges of a line (no overlaps). */
export function useSetJurisdiction() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (v: { code: string; ranges: JurisdictionRange[] }) =>
      apiFetch<MapDetail>(`/api/v1/br/map/lines/${encodeURIComponent(v.code)}/jurisdiction/`, {
        method: 'PUT',
        body: { ranges: v.ranges },
      }),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['br-map'] }),
  });
}
