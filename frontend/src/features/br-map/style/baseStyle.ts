import type { StyleSpecification } from 'maplibre-gl';
import { BR_MAP_COLORS } from '@/theme/br';

/** Where Nginx serves the base map (deploy/extra-nginx/maps.conf), same origin. */
export const BASEMAP_PATH = '/maps/bangladesh.pmtiles';

export const MAP_COLORS = BR_MAP_COLORS;

/** The country outline (Natural Earth, public domain; D-BR-111), served with the app, same origin. */
export const BORDER_PATH = '/br/bangladesh-border.geojson';

const borderSource = () =>
  ({ type: 'geojson', data: `${window.location.origin}${BORDER_PATH}` }) as const;

/** The light green country and its outline: the fill goes under the water, the outline on top. */
const countryFill = {
  id: 'bangladesh-fill',
  type: 'fill',
  source: 'bangladesh',
  paint: { 'fill-color': MAP_COLORS.bangladesh },
} as const;
const countryEdge = {
  id: 'bangladesh-edge',
  type: 'line',
  source: 'bangladesh',
  paint: { 'line-color': MAP_COLORS.bangladeshEdge, 'line-width': 1.4, 'line-opacity': 0.85 },
} as const;

/** Bangladesh: [west, south, east, north]. */
export const BD_BOUNDS: [number, number, number, number] = [88.0, 20.5, 92.8, 26.7];

/** The plain background shown while the file is checked and when it is missing: the layers still draw on it. */
export function plainStyle(): StyleSpecification {
  return {
    version: 8,
    sources: { bangladesh: borderSource() },
    layers: [
      { id: 'background', type: 'background', paint: { 'background-color': MAP_COLORS.land } },
      countryFill,
      countryEdge,
    ],
  };
}

/** Hand-written style for the Protomaps basemap tiles (source layers earth, landuse, water, roads, boundaries).
 *  No text layers: labels need glyph files (see Left TBD 8.2); the station layer of 8.3 carries the names. */
export function baseStyle(url: string = BASEMAP_PATH): StyleSpecification {
  return {
    version: 8,
    sources: {
      basemap: {
        type: 'vector',
        url: `pmtiles://${url}`,
      },
      bangladesh: borderSource(),
    },
    layers: [
      {
        id: 'background',
        type: 'background',
        paint: { 'background-color': MAP_COLORS.neighbours },
      },
      {
        id: 'earth',
        type: 'fill',
        source: 'basemap',
        'source-layer': 'earth',
        paint: { 'fill-color': MAP_COLORS.land },
      },
      countryFill,
      {
        id: 'water',
        type: 'fill',
        source: 'basemap',
        'source-layer': 'water',
        paint: { 'fill-color': MAP_COLORS.water },
      },
      {
        id: 'roads',
        type: 'line',
        source: 'basemap',
        'source-layer': 'roads',
        minzoom: 7,
        paint: {
          'line-color': MAP_COLORS.roadCase,
          'line-width': ['interpolate', ['linear'], ['zoom'], 7, 0.3, 14, 1.5],
        },
      },
      {
        id: 'boundaries',
        type: 'line',
        source: 'basemap',
        'source-layer': 'boundaries',
        paint: { 'line-color': MAP_COLORS.boundary, 'line-width': 0.8, 'line-dasharray': [3, 2] },
      },
      countryEdge,
    ],
  };
}
