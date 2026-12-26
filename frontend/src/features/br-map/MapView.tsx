import { Alert } from 'antd';
import * as maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import { Protocol } from 'pmtiles';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { BASEMAP_PATH, BD_BOUNDS, baseStyle, plainStyle } from './style/baseStyle';
import { BR_MAP_NS, registerBrMapStrings } from './i18n';

registerBrMapStrings();

// The worker file name is computed inside maplibre-gl, so Vite does not emit it; name it here so a built page has it.
maplibregl.setWorkerUrl(workerUrl);

let protocolAdded = false;
/** The `pmtiles://` protocol is registered once for the page. */
function ensureProtocol(): void {
  if (protocolAdded) return;
  maplibregl.addProtocol('pmtiles', new Protocol().tile);
  protocolAdded = true;
}

/** Is the base map file served? A 1-byte range request: a missing file is a 404 (or an HTML page from the SPA). */
export async function baseMapPresent(url: string = BASEMAP_PATH): Promise<boolean> {
  try {
    const res = await fetch(url, { headers: { Range: 'bytes=0-1' } });
    if (!(res.status === 200 || res.status === 206)) return false;
    return !(res.headers.get('content-type') ?? '').includes('text/html');
  } catch {
    return false;
  }
}

interface Props {
  /** Called once the map has loaded, to add the line, station and office layers (8.3). */
  onReady?: (map: maplibregl.Map) => void;
  height?: number | string;
}

/** The base map: Bangladesh from the self-hosted PMTiles file, or a plain background with a friendly note when the
 *  file is missing. Only same-origin requests are made. */
export default function MapView({ onReady, height = 520 }: Props) {
  const { t } = useTranslation(BR_MAP_NS);
  const box = useRef<HTMLDivElement>(null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    let map: maplibregl.Map | undefined;
    let gone = false;
    void baseMapPresent().then((present) => {
      if (gone || !box.current) return;
      setMissing(!present);
      if (present) ensureProtocol();
      map = new maplibregl.Map({
        container: box.current,
        style: present ? baseStyle() : plainStyle(),
        bounds: BD_BOUNDS,
        fitBoundsOptions: { padding: 8 },
        // Room to zoom out past the country. MapLibre will not zoom out beyond the point where these bounds fill the
        // window, and a wide window is limited by the width, so the margin is wider east-west than north-south.
        maxBounds: [
          [BD_BOUNDS[0] - 8, BD_BOUNDS[1] - 5],
          [BD_BOUNDS[2] + 8, BD_BOUNDS[3] + 5],
        ],
        attributionControl: { compact: false, customAttribution: t('attribution') },
      });
      map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
      map.on('load', () => map && onReady?.(map));
    });
    return () => {
      gone = true;
      map?.remove();
    };
    // the map is built once; onReady is read at load time
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div style={{ height, display: 'flex', flexDirection: 'column' }}>
      {missing && (
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 8 }}
          message={t('baseMissing')}
          description={t('baseMissingHint')}
        />
      )}
      <div
        ref={box}
        data-testid="br-map"
        style={{ flex: 1, minHeight: 0, borderRadius: 12, overflow: 'hidden' }}
      />
    </div>
  );
}
