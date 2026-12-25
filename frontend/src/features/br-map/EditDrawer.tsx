import { Alert, Button, Drawer, Form, Input, InputNumber, Select, Space, Switch } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { localizeDigits } from '@/i18n/digits';
import { errorText } from '@/api/errors';
import { useCreatePlace, useMapDetail, usePatchMap } from '@/api/brMap';
import type { DetailKind, JurisdictionRange, MapDetail, MapEditBody } from '@/api/brMap';
import { BR_MAP_NS, registerBrMapStrings } from './i18n';

registerBrMapStrings();

export type EditTarget =
  | { mode: 'edit'; kind: 'stations' | 'segments' | 'places'; id: string; detail: MapDetail }
  | { mode: 'create'; lat: number; lon: number };

interface Props {
  target: EditTarget;
  onClose: () => void;
  onSaved: (kind: DetailKind, id: string) => void;
}

const STATION_TYPES = ['JUNCTION', 'REGULAR', 'HALT', 'TERMINAL'];
const PLACE_KINDS = ['BRIDGE', 'LEVEL_CROSSING', 'OFFICE', 'WORKSHOP', 'OTHER'];
const GAUGES = ['BG', 'MG', 'DG'];
const TRACKS = ['S', 'D'];

const clean = (values: Record<string, unknown>): MapEditBody => {
  const out: MapEditBody = {};
  for (const [k, v] of Object.entries(values))
    if (v !== undefined)
      out[k] = (v === null || typeof v === 'number' || typeof v === 'boolean' ? v : String(v)) as
        string | number | boolean | null;
  return out;
};

/** The edit drawer of the map (docs/mockup/theme.html#map, "Edit details"): a station, a track (with its line and the
 *  jurisdiction ranges), a place, or a new place at a clicked point. Geometry is never edited here. */
export default function EditDrawer({ target, onClose, onSaved }: Props) {
  const { t, i18n } = useTranslation(BR_MAP_NS);
  const patch = usePatchMap();
  const create = useCreatePlace();
  const [error, setError] = useState<string | null>(null);
  const [form] = Form.useForm();
  const detail = target.mode === 'edit' ? target.detail : undefined;
  const lineCode =
    detail?.kind === 'segment' && typeof detail.line === 'object' ? detail.line.code : null;
  const line = useMapDetail(lineCode ? 'lines' : null, lineCode);
  const [ranges, setRanges] = useState<JurisdictionRange[] | null>(null);
  const shownRanges: JurisdictionRange[] =
    ranges ??
    line.data?.jurisdiction?.map((j) => ({
      km_from: j.km_from,
      km_to: j.km_to,
      office: j.office,
    })) ??
    [];

  const stores = (line.data?.stores ?? []).map((s) => ({
    value: s.key,
    label: i18n.language === 'bn' ? s.name_bn : s.name_en,
  }));

  const fail = (e: unknown) => setError(errorText(e));
  const save = async () => {
    setError(null);
    let values: MapEditBody;
    try {
      values = clean(await form.validateFields());
    } catch {
      return; // the form shows what is missing
    }
    try {
      if (target.mode === 'create') {
        const made = await create.mutateAsync({
          ...values,
          lat: Number(target.lat.toFixed(6)), // the server keeps six decimals and refuses more
          lon: Number(target.lon.toFixed(6)),
        });
        onSaved('places', made.id);
        return;
      }
      const { kind, id } = target;
      const own: MapEditBody = {};
      const lineBody: MapEditBody = {};
      const lineKeys: Record<string, string> = {
        line_name_bn: 'name_bn',
        line_name_en: 'name_en',
        line_gauge: 'gauge',
        line_track: 'track',
        line_traction: 'traction',
        line_mps: 'mps_kmh',
      };
      for (const [k, v] of Object.entries(values)) {
        if (k in lineKeys) {
          if (form.isFieldTouched(k)) lineBody[lineKeys[k]!] = v; // a track save does not edit the line
        } else own[k] = v;
      }
      if (kind === 'segments') {
        // the form shows the inherited value; only what the person changed becomes an override
        for (const k of ['gauge', 'track', 'mps_kmh']) {
          if (!form.isFieldTouched(k)) delete own[k];
          else if (own[k] === undefined) own[k] = k === 'mps_kmh' ? null : ''; // cleared = the line's own value
        }
      }
      // one request, all or nothing: the track, its line's details and the km ranges
      const body = {
        ...own,
        ...(kind === 'segments' && Object.keys(lineBody).length ? { line: lineBody } : {}),
        ...(kind === 'segments' && ranges ? { ranges } : {}),
      };
      if (Object.keys(body).length) await patch.mutateAsync({ kind, id, body });
      onSaved(kind, id);
    } catch (e) {
      fail(e);
    }
  };

  const sel = (items: string[], ns: string) =>
    items.map((v) => ({ value: v, label: t(`${ns}.${v}`) }));
  const text = (name: string, label: string, area = false) => (
    <Form.Item name={name} label={t(label)}>
      {area ? <Input.TextArea rows={2} /> : <Input />}
    </Form.Item>
  );
  const num = (name: string, label: string, step = 1) => (
    <Form.Item name={name} label={t(label)}>
      <InputNumber min={0} step={step} style={{ width: '100%' }} />
    </Form.Item>
  );
  const names = (
    <>
      <Form.Item
        name="name_bn"
        label={t('edit.nameBn')}
        rules={[{ required: true, message: t('edit.required') }]}
      >
        <Input />
      </Form.Item>
      <Form.Item
        name="name_en"
        label={t('edit.nameEn')}
        rules={[{ required: true, message: t('edit.required') }]}
      >
        <Input />
      </Form.Item>
    </>
  );

  const initial: Record<string, unknown> = {};
  if (detail?.kind === 'station')
    Object.assign(initial, {
      name_bn: detail.name_bn,
      name_en: detail.name_en,
      type: detail.type,
      platforms: detail.platforms,
      elevation_m: detail.elevation_m,
      zone: detail.zone,
      address: detail.address,
      details_bn: detail.details_bn,
      details_en: detail.details_en,
      active: detail.active ?? true,
    });
  if (detail?.kind === 'place')
    Object.assign(initial, {
      kind: detail.place_kind,
      name_bn: detail.name_bn,
      name_en: detail.name_en,
      km: detail.km,
      details_bn: detail.details_bn,
      details_en: detail.details_en,
      line: typeof detail.line === 'string' ? detail.line : '',
      active: detail.active ?? true,
    });
  if (detail?.kind === 'segment')
    Object.assign(initial, {
      gauge: detail.gauge,
      track: detail.track,
      mps_kmh: detail.mps_kmh,
      line_traction: detail.traction,
      line_name_bn: typeof detail.line === 'object' ? detail.line.name_bn : '',
      line_name_en: typeof detail.line === 'object' ? detail.line.name_en : '',
    });
  if (target.mode === 'create') Object.assign(initial, { kind: 'LEVEL_CROSSING' });

  const title =
    target.mode === 'create'
      ? t('edit.addPlace')
      : t('edit.title', { what: t(`kind.${detail?.kind ?? 'place'}`) });
  const busy = patch.isPending || create.isPending;

  const setRange = (i: number, change: Partial<JurisdictionRange>) =>
    setRanges(shownRanges.map((r, j) => (j === i ? { ...r, ...change } : r)));

  return (
    <Drawer
      open
      title={title}
      width={420}
      onClose={onClose}
      destroyOnHidden
      extra={
        <Space>
          <Button onClick={onClose}>{t('edit.cancel')}</Button>
          <Button type="primary" loading={busy} onClick={() => void save()}>
            {t('edit.save')}
          </Button>
        </Space>
      }
    >
      {error && <Alert className="br-map-error" type="error" showIcon message={error} />}
      {target.mode === 'create' && (
        <p className="br-map-note">
          {localizeDigits(
            t('edit.position', { lat: target.lat.toFixed(5), lon: target.lon.toFixed(5) }),
            i18n.language,
          )}
        </p>
      )}
      <Form form={form} layout="vertical" initialValues={initial}>
        {(target.mode === 'create' || detail?.kind === 'place' || detail?.kind === 'station') &&
          names}
        {detail?.kind === 'station' && (
          <>
            <Form.Item name="type" label={t('info.type')}>
              <Select options={sel(STATION_TYPES, 'stationType')} />
            </Form.Item>
            {num('platforms', 'info.platforms')}
            {num('elevation_m', 'info.elevation', 0.5)}
            {text('zone', 'info.zone')}
            {text('address', 'edit.address', true)}
          </>
        )}
        {target.mode !== 'create' && (detail?.kind === 'station' || detail?.kind === 'place') && (
          <Form.Item name="active" label={t('edit.active')} valuePropName="checked">
            <Switch />
          </Form.Item>
        )}
        {(target.mode === 'create' || detail?.kind === 'place') && (
          <>
            <Form.Item name="kind" label={t('info.type')}>
              <Select options={sel(PLACE_KINDS, 'placeKind')} />
            </Form.Item>
            {text('line', 'info.line')}
            {num('km', 'edit.km', 0.1)}
          </>
        )}
        {detail?.kind === 'segment' && (
          <>
            <h5>{t('edit.segment')}</h5>
            <p className="br-map-note">{t('edit.blankIsLine')}</p>
            <Form.Item name="gauge" label={t('info.gauge')}>
              <Select allowClear options={sel(GAUGES, 'gauge')} />
            </Form.Item>
            <Form.Item name="track" label={t('info.track')}>
              <Select allowClear options={sel(TRACKS, 'track')} />
            </Form.Item>
            {num('mps_kmh', 'info.mps')}
            <h5>{t('edit.line')}</h5>
            <Form.Item name="line_name_bn" label={t('edit.nameBn')}>
              <Input />
            </Form.Item>
            <Form.Item name="line_name_en" label={t('edit.nameEn')}>
              <Input />
            </Form.Item>
            {line.data && (
              <>
                <Form.Item
                  name="line_gauge"
                  label={t('edit.lineGauge')}
                  initialValue={line.data.gauge}
                >
                  <Select options={sel(GAUGES, 'gauge')} />
                </Form.Item>
                <Form.Item
                  name="line_track"
                  label={t('edit.lineTrack')}
                  initialValue={line.data.track}
                >
                  <Select options={sel(TRACKS, 'track')} />
                </Form.Item>
              </>
            )}
            {text('line_traction', 'info.traction')}
          </>
        )}
        {(target.mode === 'create' || detail?.kind !== 'segment') && (
          <>
            {text('details_bn', 'edit.detailsBn', true)}
            {text('details_en', 'edit.detailsEn', true)}
          </>
        )}
      </Form>
      {detail?.kind === 'segment' && lineCode && (
        <section aria-label={t('edit.jurisdiction')}>
          <h5>{t('edit.jurisdiction')}</h5>
          <p className="br-map-note">{t('edit.noOverlap')}</p>
          {(line.data?.gaps?.length ?? 0) > 0 && (
            <p className="br-map-note" role="status">
              {t('edit.gaps', {
                list: line.data?.gaps?.map((g) => `${g.km_from}–${g.km_to}`).join(', '),
              })}
            </p>
          )}
          {shownRanges.map((r, i) => (
            <Space key={i} style={{ marginBottom: 6 }} align="center">
              <InputNumber
                aria-label={t('edit.kmFrom')}
                min={0}
                step={0.1}
                value={Number(r.km_from)}
                onChange={(v) => setRange(i, { km_from: v ?? 0 })}
              />
              <InputNumber
                aria-label={t('edit.kmTo')}
                min={0}
                step={0.1}
                value={Number(r.km_to)}
                onChange={(v) => setRange(i, { km_to: v ?? 0 })}
              />
              <Select
                aria-label={t('edit.office')}
                style={{ width: 130 }}
                value={r.office}
                showSearch
                optionFilterProp="label"
                options={stores}
                onChange={(v) => setRange(i, { office: v })}
              />
              <Button
                aria-label={t('edit.removeRange')}
                onClick={() => setRanges(shownRanges.filter((_, j) => j !== i))}
              >
                ×
              </Button>
            </Space>
          ))}
          <Button
            onClick={() =>
              setRanges([...shownRanges, { km_from: 0, km_to: 0, office: stores[0]?.value ?? '' }])
            }
          >
            {t('edit.addRange')}
          </Button>
        </section>
      )}
    </Drawer>
  );
}
